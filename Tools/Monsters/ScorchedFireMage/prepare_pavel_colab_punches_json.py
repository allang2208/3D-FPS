"""Offline NumPy/SciPy pre-processor converting User-Selected Colab HY-Motion #1 (R2_v01) & #4 (R3_v01)
SMPL-H `.npz` candidates into UE5 component-space (+X left, +Y fwd, +Z up, cm), heading-aligned,
60fps time-warped (exact Contact @ 0.550s = f33), and Gaussian-smoothed pure JSON for UE 5.8 Python baking."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as R

COLAB_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ScorchedFireMage\MotionsColab")
OUT_JSON = COLAB_ROOT / "warped_punches_60fps.json"

FPS = 60
SMPLH_PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19]
SMPLH_NAMES = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
SI = {n: i for i, n in enumerate(SMPLH_NAMES)}
S_SMPL_TO_UE = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]], dtype=np.float64)


def mix_rot_mat(m0: np.ndarray, m1: np.ndarray, u: float) -> np.ndarray:
    u = float(np.clip(u, 0.0, 1.0))
    rv = R.from_matrix(m0.T @ m1).as_rotvec()
    return m0 @ R.from_rotvec(rv * u).as_matrix()


def gaussian_smooth(arr: np.ndarray, win: int = 5) -> np.ndarray:
    if win < 3 or arr.shape[0] < 5:
        return arr.copy()
    w = int(win) | 1
    r = w // 2
    x = np.arange(-r, r + 1, dtype=np.float64)
    k = np.exp(-0.5 * (x / max(0.8, r / 2.0)) ** 2)
    k /= k.sum()
    flat = arr.reshape(arr.shape[0], -1)
    out = np.zeros_like(flat)
    for c in range(flat.shape[1]):
        out[:, c] = np.convolve(np.pad(flat[:, c], (r, r), mode="edge"), k, mode="valid")
    return out.reshape(arr.shape)


def process_variant(npz_path: Path, n_frames: int, knots_t: list[float], knots_f: list[float]) -> dict:
    raw = np.load(str(npz_path), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_b = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    j3d = np.asarray(raw["joints3d"], dtype=np.float64).reshape(poses.shape[0], 22, 3)
    t_src = poses_b.shape[0]

    r_loc = np.zeros((t_src, 22, 3, 3), dtype=np.float64)
    for t in range(t_src):
        r_loc[t] = R.from_rotvec(poses_b[t]).as_matrix()
    r_glob = np.zeros_like(r_loc)
    for j in range(22):
        p = SMPLH_PARENTS[j]
        r_glob[:, j] = r_loc[:, j] if p < 0 else (r_glob[:, p] @ r_loc[:, j])

    # SMPL-H -> UE5 MetaHuman (+X left, +Y forward, +Z up, cm)
    r_ue = np.einsum("ij,tnjk,lk->tnil", S_SMPL_TO_UE, r_glob, S_SMPL_TO_UE)
    jw_ue = ((j3d + trans[:, None, :]) @ S_SMPL_TO_UE.T) * 100.0

    # Align overall punch heading cleanly onto dead-center +Y forward
    peak_src = int(round(knots_f[knots_t.index(0.55)]))
    punch_xy = jw_ue[peak_src, SI["L_Wrist"], :2] - jw_ue[0, SI["Pelvis"], :2]
    if np.linalg.norm(punch_xy) > 15.0:
        yaw_err = math.atan2(float(punch_xy[0]), float(punch_xy[1]))
        rz = R.from_euler("z", yaw_err, degrees=False).as_matrix()
        piv = jw_ue[0, 0].copy()
        jw_ue = (jw_ue - piv[None, None, :]) @ rz.T + piv[None, None, :]
        r_ue = np.einsum("ij,tnjk->tnik", rz, r_ue)

    foot_z_min = float(np.min(jw_ue[:, [SI["L_Ankle"], SI["R_Ankle"], SI["L_Foot"], SI["R_Foot"]], 2]))
    jw_ue[:, :, 2] -= foot_z_min
    jw_ue[:, :, 0] -= jw_ue[0, 0, 0]
    jw_ue[:, :, 1] -= jw_ue[0, 0, 1]

    t_arr = np.arange(n_frames, dtype=np.float64) / float(FPS)
    tau_arr = np.interp(t_arr, np.asarray(knots_t, dtype=np.float64), np.asarray(knots_f, dtype=np.float64))

    r_s = np.zeros((n_frames, 22, 3, 3), dtype=np.float64)
    j_s = np.zeros((n_frames, 22, 3), dtype=np.float64)
    for k, tau in enumerate(tau_arr):
        i0 = int(math.floor(tau))
        i1 = min(t_src - 1, i0 + 1)
        u = float(tau - i0)
        j_s[k] = (1.0 - u) * jw_ue[i0] + u * jw_ue[i1]
        for j in range(22):
            r_s[k, j] = mix_rot_mat(r_ue[i0, j], r_ue[i1, j], u)

    j_s = gaussian_smooth(j_s, 5)
    q_s = np.zeros((n_frames, 22, 4), dtype=np.float64)
    for j in range(22):
        qs = R.from_matrix(r_s[:, j]).as_quat()
        for k in range(1, n_frames):
            if float(qs[k] @ qs[k - 1]) < 0.0:
                qs[k] = -qs[k]
        qs = gaussian_smooth(qs, 5)
        qs /= np.maximum(np.linalg.norm(qs, axis=-1, keepdims=True), 1e-10)
        q_s[:, j] = qs

    c_arm = float(np.linalg.norm(j_s[0, SI["L_Elbow"]] - j_s[0, SI["L_Shoulder"]]) + np.linalg.norm(j_s[0, SI["L_Wrist"]] - j_s[0, SI["L_Elbow"]]))
    c_leg = float(np.linalg.norm(j_s[0, SI["L_Knee"]] - j_s[0, SI["L_Hip"]]) + np.linalg.norm(j_s[0, SI["L_Ankle"]] - j_s[0, SI["L_Knee"]]))
    return {
        "source_npz": str(npz_path),
        "sha256": hashlib.sha256(npz_path.read_bytes()).hexdigest(),
        "n_frames": n_frames,
        "duration": round((n_frames - 1) / float(FPS), 6),
        "arm_len": round(c_arm, 4),
        "leg_len": round(c_leg, 4),
        "Q": np.round(q_s, 6).tolist(),  # (N, 22, 4) xyzw UE component-space world rotations
        "J": np.round(j_s, 4).tolist(),  # (N, 22, 3) cm UE component-space joint positions
    }


def main():
    v1 = process_variant(
        COLAB_ROOT / "LeftPunch_R2/Candidates/pavel_lpunch_r2_v01.npz",
        n_frames=73,
        knots_t=[0.00, 0.14, 0.36, 0.44, 0.55, 0.68, 0.90, 1.20],
        knots_f=[0.0,  5.0,  8.0,  9.5,  16.0, 22.0, 38.0, 59.0],
    )
    v4 = process_variant(
        COLAB_ROOT / "LeftPunch_R3/Candidates/pavel_lpunch_r3_v01.npz",
        n_frames=77,
        knots_t=[0.00, 0.14, 0.38, 0.45, 0.55, 0.70, 0.96, 76.0 / 60.0],
        knots_f=[0.0,  7.0,  13.5, 14.5, 20.0, 27.0, 44.0, 65.0],
    )
    payload = {"fps": FPS, "joint_names": SMPLH_NAMES, "variant_1_R2_v01": v1, "variant_4_R3_v01": v4}
    OUT_JSON.write_text(json.dumps(payload), encoding="utf-8")
    print(f"[WARP-JSON-OK] {OUT_JSON} ({OUT_JSON.stat().st_size // 1024} KB)", flush=True)


if __name__ == "__main__":
    main()
