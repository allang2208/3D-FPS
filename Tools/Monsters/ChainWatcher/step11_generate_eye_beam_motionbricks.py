"""Step 11: Generate Commercial-Clean 「眼球虚空激光 (Eyeball Laser)」 Attack Animation
for ChainWatcher using Local NVIDIA MotionBricks v0.2.0 (SOMA FP16 TensorRT on RTX 3080 Ti).

Choreography (100% Commercial, 0 NVIDIA demo BVHs):
  - Starts & ends from unified commercial MotionBricks `cw_mb_idle.npz`.
  - Stage 1 (charge_hoist, 0.00 -> 1.35 s): Wide bracing stance, right arm HEAVES the massive 170 kg
    6-lantern bundle up to chest/shoulder height forward-right (visibly siphoning energy from all
    6 lanterns up into the giant eyeball!), left arm clamps to giant eyeball temple bracing skull pressure.
  - Stage 2 (ignite_recoil, 1.35 -> 1.65 s): Sharp beam ignition recoil kickback (upper chest & giant
    eyeball snap back, knees sink deeper to absorb thrust, right arm drops as heavy counterweight).
  - Stage 3-4 (fire_sweep_left / fire_sweep_right, 1.65 -> 3.75 s): Sustained 2.40 s beam channel
    with locked grounded wide stance and slow oppressive upper-torso sweep.
  - Stage 5 (exhaust_recover, 3.75 -> 4.40 s): Heavy exhausted lower back into unified Idle[0].

Outputs (WORKFLOW.md §4.1):
  - Raw .npz / .bvh / provenance.json:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/MotionBricks_EyeBeam_20261216/
  - Skeleton preview sheet & GIF:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/MotionBricks_EyeBeam_20261216/
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

MOTIONBRICKS_ROOT = Path(os.environ.get("MOTIONBRICKS_ROOT", r"E:\Tools\motionbricks"))
PIPELINE_DIR      = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
CW_TOOLS_DIR      = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
for p in (str(MOTIONBRICKS_ROOT), str(PIPELINE_DIR), str(CW_TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

# Always chdir to MOTIONBRICKS_ROOT so TensorRT reuses E:\Tools\motionbricks\.trt-cache instantly!
os.chdir(str(MOTIONBRICKS_ROOT))

import warp as wp
if os.environ.get("WARP_CACHE_DIR"):
    wp.config.kernel_cache_dir = os.environ["WARP_CACHE_DIR"]

from motionbricks.inference.builder import TensorRTBuildOptions
from motionbricks.io.usd import load_skeleton_from_usd
from motionbricks.io.utils import SOMA_SKELETON_PRIM_PATH, get_asset_file
from motionbricks.model.config import MotionBricksInferenceConfig
from motionbricks.model.contract import MODEL_POSES_PER_TOKEN, MODEL_SAMPLE_RATE
from motionbricks.model.soma.contract import SOMA_N1_FP16_ONNX_PATH
from motionbricks.model.soma.engine import MotionBricksSOMAEngine

import motionbricks_bridge as mb
import step6_generate_lantern_whip_motionbricks as s6

IDLE_SRC_NPZ = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\MotionBricks_FullSuite_20261216\Candidates\cw_mb_idle.npz")
OUT_SRC_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\MotionBricks_EyeBeam_20261216")
OUT_CAND_DIR = OUT_SRC_DIR / "Candidates"
OUT_REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\MotionBricks_EyeBeam_20261216")


def get_eye_beam_spec() -> Dict[str, Any]:
    # SOMA world axes: +X = Left, -X = Right, +Y = Up, +Z = Forward
    return {
        "name": "cw_atk_eye_beam_v01",
        "title": "眼球虚空激光（举灯蓄能虹吸→开火后坐压腿→持续扫射→力竭收势）",
        "stages": [
            {
                "label": "charge_hoist",
                "tokens": (10,),  # ~40 frames @ 30fps -> 1.33s Charge!
                "root_xz": (0.00, 0.04),
                "hips_ypr":  (-8, 12, -3),
                "chest_ypr": (-14, 18, -4),
                "head_ypr":  (0, 6, 0),
                # Right arm HEAVES the 6-lantern bundle cleanly OUTWARD-UPWARD-FORWARD (100% clean silhouette, zero shoulder overlap!)
                "r_upper": (-0.80, 0.16, 0.58),
                "r_lower": (-0.66, 0.44, 0.61),
                "r_pole":  (-0.3, -0.7, 0.5),
                # Left arm clamps up toward giant eyeball temple bracing skull pressure!
                "l_upper": (0.72, 0.22, 0.66),
                "l_lower": (-0.28, 0.78, 0.56),
                "l_pole":  (0.6, -0.4, 0.5),
                # Wide planted heavy giant stance
                "l_thigh": (0.24, -0.78, 0.58),
                "l_shin":  (0.14, -0.98, 0.14),
                "r_thigh": (-0.28, -0.82, -0.50),
                "r_shin":  (-0.20, -0.94, -0.28),
                "l_foot_yaw": 12.0,
                "r_foot_yaw": -18.0,
            },
            {
                "label": "ignite_recoil",
                "tokens": (6,),   # ~24 frames -> sharp ignition recoil kickback!
                "root_xz": (0.00, -0.14),
                "hips_ypr":  (4, 4, 2),
                "chest_ypr": (6, -12, 2),
                "head_ypr":  (0, -6, 0),
                # Right fist drops lower-outward as massive 170kg counterweight absorbing beam thrust!
                "r_upper": (-0.78, -0.34, 0.52),
                "r_lower": (-0.62, -0.14, 0.77),
                "r_pole":  (-0.1, -0.6, 0.8),
                # Left claw arm braces aggressively forward-left (dark-fantasy channeling grip, not T-pose!)
                "l_upper": (0.64, -0.32, 0.70),
                "l_lower": (0.18, 0.18, 0.96),
                "l_pole":  (0.4, -0.6, 0.6),
                # Deep braced squat legs absorbing laser kickback
                "l_thigh": (0.26, -0.68, 0.68),
                "l_shin":  (0.16, -0.98, 0.12),
                "r_thigh": (-0.30, -0.74, -0.60),
                "r_shin":  (-0.22, -0.92, -0.32),
                "l_foot_yaw": 12.0,
                "r_foot_yaw": -18.0,
            },
            {
                "label": "fire_sweep_left",
                "tokens": (7,),   # ~28 frames -> sustained beam sweeping gently left
                "root_xz": (0.02, -0.14),
                "hips_ypr":  (8, 8, 3),
                "chest_ypr": (16, -6, 3),
                "head_ypr":  (10, -2, -2),
                "r_upper": (-0.76, -0.44, 0.48),
                "r_lower": (-0.58, -0.20, 0.79),
                "r_pole":  (-0.1, -0.6, 0.8),
                "l_upper": (0.60, -0.38, 0.70),
                "l_lower": (0.12, 0.12, 0.98),
                "l_pole":  (0.4, -0.6, 0.6),
                "l_thigh": (0.26, -0.68, 0.68),
                "l_shin":  (0.16, -0.98, 0.12),
                "r_thigh": (-0.30, -0.74, -0.60),
                "r_shin":  (-0.22, -0.92, -0.32),
                "l_foot_yaw": 12.0,
                "r_foot_yaw": -18.0,
            },
            {
                "label": "fire_sweep_right",
                "tokens": (7,),   # ~28 frames -> sustained beam sweeping smoothly back across right
                "root_xz": (-0.02, -0.12),
                "hips_ypr":  (-8, 8, -3),
                "chest_ypr": (-16, -6, -3),
                "head_ypr":  (-10, -2, 2),
                "r_upper": (-0.82, -0.40, 0.41),
                "r_lower": (-0.66, -0.18, 0.73),
                "r_pole":  (-0.1, -0.6, 0.8),
                "l_upper": (0.54, -0.38, 0.75),
                "l_lower": (0.04, 0.08, 0.99),
                "l_pole":  (0.4, -0.6, 0.6),
                "l_thigh": (0.26, -0.68, 0.68),
                "l_shin":  (0.16, -0.98, 0.12),
                "r_thigh": (-0.30, -0.74, -0.60),
                "r_shin":  (-0.22, -0.92, -0.32),
                "l_foot_yaw": 12.0,
                "r_foot_yaw": -18.0,
            },
            {"label": "exhaust_recover", "tokens": (6,), "to_idle": True},
        ],
    }


def main():
    OUT_CAND_DIR.mkdir(parents=True, exist_ok=True)
    OUT_REV_DIR.mkdir(parents=True, exist_ok=True)

    wp.init()
    wp.set_device("cuda:0")
    skel = load_skeleton_from_usd(
        get_asset_file("human", "soma_base_skel_minimal_no_root.usd"),
        SOMA_SKELETON_PRIM_PATH,
    )
    builder = s6.SOMAPoseBuilder(skel)
    idle_ctx_np = builder.load_idle_context_from_npz(IDLE_SRC_NPZ)

    opts = TensorRTBuildOptions(enable_fp16=True)
    vspec = get_eye_beam_spec()

    with MotionBricksSOMAEngine(SOMA_N1_FP16_ONNX_PATH, build_options=opts) as engine, wp.ScopedStream(engine.stream):
        context = engine.create_input(skel)
        target = engine.create_input(skel)
        output = engine.create_output(skel)

        all_poses: List[np.ndarray] = []
        all_fc: List[np.ndarray] = []
        gen_ms: List[float] = []
        stage_frames: List[Dict[str, Any]] = []

        ctx_np = idle_ctx_np.copy()
        for s_idx, stage in enumerate(vspec["stages"]):
            if stage.get("to_idle"):
                tgt_np = idle_ctx_np[0:1].copy()
            else:
                tgt_np = s6.build_world_combat_pose(builder, stage)[None, :, :]

            ctx_wp = wp.array(ctx_np, dtype=wp.transform, device="cuda:0")
            tgt_wp = wp.array(tgt_np, dtype=wp.transform, device="cuda:0")
            context.update_from_poses(ctx_wp, stream=engine.stream)
            target.update_from_poses(tgt_wp, stream=engine.stream)

            cfg = MotionBricksInferenceConfig(
                allowed_token_counts=stage["tokens"],
                correct_generated_diff=True,
            )
            t0 = time.perf_counter()
            engine.generate_animation(context, target, output, config=cfg)
            engine.synchronize()
            dt_ms = (time.perf_counter() - t0) * 1000.0
            gen_ms.append(round(dt_ms, 2))

            n_f = int(output.num_frames)
            seg_poses = output.poses[:n_f].numpy()
            seg_fc = output.foot_contacts[:n_f].numpy()
            if s_idx > 0 and n_f > 1:
                seg_poses = seg_poses[1:]
                seg_fc = seg_fc[1:]
            all_poses.append(seg_poses)
            all_fc.append(seg_fc)
            stage_frames.append({"label": stage["label"], "frames": int(len(seg_poses)), "ms": round(dt_ms, 2)})
            ctx_np = output.poses[n_f - MODEL_POSES_PER_TOKEN : n_f].numpy().copy()

        merged_poses = np.concatenate(all_poses, axis=0)
        merged_fc = np.concatenate(all_fc, axis=0)
        poses_52, trans, joints3d_22, rt_err = mb.soma_local_poses_to_smplh22(merged_poses, skel)
        assert rt_err < 1e-4, f"Roundtrip error {rt_err} too high!"

        out_npz = OUT_CAND_DIR / f"{vspec['name']}.npz"
        out_bvh = OUT_CAND_DIR / f"{vspec['name']}.bvh"
        np.savez_compressed(
            str(out_npz),
            poses=poses_52,
            trans=trans,
            joints3d=joints3d_22,
            fps=np.float32(MODEL_SAMPLE_RATE),
            joint_names=np.array(mb.SMPLH_BODY_NAMES, dtype=str),
            foot_contacts=merged_fc.astype(np.float32),
            source_engine=np.array(["motionbricks_soma_fp16"], dtype=str),
            source_skeleton=np.array(["somaskel77"], dtype=str),
        )
        mb.export_smplh_bvh(poses_52, trans, out_bvh, fps=MODEL_SAMPLE_RATE)
        metrics = mb.compute_metrics(joints3d_22, MODEL_SAMPLE_RATE)

        print(f"[MotionBricks OK] {vspec['name']}: {metrics['frames']}f ({metrics['duration_sec']}s), "
              f"TRT={sum(gen_ms):.1f}ms, stages={stage_frames}, slide={metrics['foot_slide_cm_s']}cm/s, rt_err={rt_err:.2e}",
              flush=True)

        prov = {
            "monster": "ChainWatcher",
            "attack": "EyeballLaser",
            "engine": "NVIDIA MotionBricks v0.2.0 (MotionBricks-SOMA-RP-v1 FP16 TensorRT)",
            "license": "NVIDIA Open Model Agreement (commercial OK; 0 demo BVHs used)",
            "context_source": str(IDLE_SRC_NPZ),
            "npz_path": str(out_npz),
            "bvh_path": str(out_bvh),
            "gen_ms_per_stage": gen_ms,
            "total_gen_ms": round(sum(gen_ms), 2),
            "stages": stage_frames,
            "roundtrip_max_err": float(f"{rt_err:.3e}"),
            **metrics,
        }
        (OUT_SRC_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
        (OUT_REV_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
