"""Step 15: Generate Attack #1 (`A_SC_Attack_WideSweep` — 巨臂大弧度撕裂横扫挥击)
for SK_SteleCantor using Local RTX 3080 Ti NVIDIA MotionBricks FP16 (`MotionBricks-SOMA-RP-v1`, commercial clean,
0 demo BVHs used). Generates 210+ deg full-extension right-arm + spiked bronze ring sweeping cleave
anchored cleanly to `SC_IDLE_OPEN`."""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

MOTIONBRICKS_ROOT = Path(os.environ.get("MOTIONBRICKS_ROOT", r"E:\Tools\motionbricks"))
PIPELINE_DIR      = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
CW_TOOLS_DIR      = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
SC_TOOLS_DIR      = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\SteleCantor")
for p in (str(MOTIONBRICKS_ROOT), str(PIPELINE_DIR), str(CW_TOOLS_DIR), str(SC_TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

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
import step10_generate_basic_suite_motionbricks as s10

OUT_SRC_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\MotionBricks_Combat_20261224")
OUT_CAND_DIR = OUT_SRC_DIR / "Candidates"
OUT_REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\HedgeMaze\20261224-SteleCantor-BasicAnims-V1")


def main() -> None:
    OUT_CAND_DIR.mkdir(parents=True, exist_ok=True)
    OUT_REV_DIR.mkdir(parents=True, exist_ok=True)

    wp.init()
    wp.set_device("cuda:0")
    skel = load_skeleton_from_usd(
        get_asset_file("human", "soma_base_skel_minimal_no_root.usd"),
        SOMA_SKELETON_PRIM_PATH,
    )
    builder = s6.SOMAPoseBuilder(skel)
    opts = TensorRTBuildOptions(enable_fp16=True)

    # Exact SC_IDLE_OPEN anchor (matches step10 basic suite 1:1!)
    idle_open = s10.make_sc_base(
        hips_ypr=(0.0, 8.0, 0.0),
        chest_ypr=(0.0, 15.0, 0.0),
        head_ypr=(0.0, 4.0, 0.0),
        r_upper=(-0.38, -0.88, 0.26),
        r_lower=(-0.20, -0.74, 0.64),
        l_upper=(0.38, -0.88, 0.26),
        l_lower=(0.20, -0.74, 0.64),
        l_thigh=(0.13, -0.94, 0.28),
        l_shin=(0.11, -0.99, 0.06),
        r_thigh=(-0.14, -0.95, -0.22),
        r_shin=(-0.11, -0.98, -0.14),
    )

    # 4-Stage Massive 210-Deg Full-Extension Wide Arm Sweep (SOMA: +X Left, +Y Up, +Z Forward)
    # Positive yaw_y rotates +Z toward +X (turning LEFT); negative yaw_y rotates +Z toward -X (coiling RIGHT)!
    stages = [
        {
            "label": "deep_wide_coil",
            "tokens": (7,),
            **s10.make_sc_base(
                root_xz=(-0.06, 0.08),
                hips_ypr=(-36.0, 14.0, -4.0),
                chest_ypr=(-58.0, 20.0, -6.0),
                head_ypr=(-12.0, 4.0, -4.0),  # Eyes/fissure stay locked forward on player!
                # RIGHT ARM + spiked bronze ring reaches FAR OUTWARD & BACKWARD nearly full extension!
                r_upper=(-0.80, 0.16, -0.58),
                r_lower=(-0.82, 0.24, -0.52),
                r_pole=(0.0, 1.0, 0.2),
                # LEFT ARM extends forward-left as tracking counterbalance claw!
                l_upper=(0.48, -0.22, 0.85),
                l_lower=(0.26, -0.10, 0.96),
                l_pole=(-0.4, 0.2, 1.0),
                # Wide rooted predator stance (left foot forward, right braced back!)
                l_thigh=(0.20, -0.78, 0.59),
                l_shin=(0.16, -0.98, 0.08),
                r_thigh=(-0.22, -0.82, -0.52),
                r_shin=(-0.18, -0.94, -0.28),
                l_foot_yaw=14.0, r_foot_yaw=-24.0,
            ),
        },
        {
            "label": "explosive_sweep_apex",
            "tokens": (6,),
            **s10.make_sc_base(
                root_xz=(0.04, 0.22),
                hips_ypr=(22.0, 16.0, 4.0),
                chest_ypr=(38.0, 24.0, 5.0),
                head_ypr=(6.0, -4.0, 4.0),
                # RIGHT ARM rips dead-front at FULL HORIZONTAL EXTENSION across player eye-level!
                r_upper=(-0.14, 0.10, 0.98),
                r_lower=(0.26, 0.04, 0.96),
                r_pole=(0.2, 1.0, 0.1),
                # LEFT ARM whips backward-left for massive counterweight rotational torque!
                l_upper=(0.74, -0.26, -0.62),
                l_lower=(0.56, -0.34, -0.76),
                l_pole=(0.0, 0.8, -0.6),
                l_thigh=(0.20, -0.74, 0.64),
                l_shin=(0.16, -0.98, 0.04),
                r_thigh=(-0.22, -0.84, -0.49),
                r_shin=(-0.18, -0.92, -0.34),
                l_foot_yaw=16.0, r_foot_yaw=-18.0,
            ),
        },
        {
            "label": "heavy_follow_through",
            "tokens": (6,),
            **s10.make_sc_base(
                root_xz=(0.08, 0.26),
                hips_ypr=(42.0, 18.0, 6.0),
                chest_ypr=(68.0, 26.0, 8.0),
                head_ypr=(16.0, 4.0, 6.0),
                # RIGHT ARM carries ALL THE WAY PAST left flank with heavy stone momentum!
                r_upper=(0.74, -0.14, 0.66),
                r_lower=(0.86, -0.24, 0.45),
                r_pole=(0.1, 1.0, 0.2),
                l_upper=(0.68, -0.38, -0.62),
                l_lower=(0.48, -0.46, -0.74),
                l_pole=(0.0, 0.8, -0.6),
                l_thigh=(0.22, -0.74, 0.64),
                l_shin=(0.18, -0.97, 0.08),
                r_thigh=(-0.20, -0.86, -0.46),
                r_shin=(-0.16, -0.94, -0.30),
                l_foot_yaw=20.0, r_foot_yaw=-10.0,
            ),
        },
        {
            "label": "recover_idle_open",
            "tokens": (7,),
            **idle_open,
        },
    ]

    with MotionBricksSOMAEngine(SOMA_N1_FP16_ONNX_PATH, build_options=opts) as engine, wp.ScopedStream(engine.stream):
        context = engine.create_input(skel)
        target = engine.create_input(skel)
        output = engine.create_output(skel)

        base_p = s10.build_pose_grounded(builder, idle_open)
        ctx_np = np.repeat(base_p[None, :, :], MODEL_POSES_PER_TOKEN, axis=0)
        all_poses, all_fc, gen_ms, stage_info = [], [], [], []

        for s_idx, stage in enumerate(stages):
            tgt_np = s10.build_pose_grounded(builder, stage)[None, :, :]
            context.update_from_poses(wp.array(ctx_np, dtype=wp.transform, device="cuda:0"), stream=engine.stream)
            target.update_from_poses(wp.array(tgt_np, dtype=wp.transform, device="cuda:0"), stream=engine.stream)
            cfg = MotionBricksInferenceConfig(allowed_token_counts=stage["tokens"], correct_generated_diff=True)
            t0 = time.perf_counter()
            engine.generate_animation(context, target, output, config=cfg)
            engine.synchronize()
            dt_ms = (time.perf_counter() - t0) * 1000.0
            gen_ms.append(round(dt_ms, 2))
            n_f = int(output.num_frames)
            seg_p = output.poses[:n_f].numpy()
            seg_fc = output.foot_contacts[:n_f].numpy()
            if s_idx > 0 and n_f > 1:
                seg_p = seg_p[1:]
                seg_fc = seg_fc[1:]
            all_poses.append(seg_p)
            all_fc.append(seg_fc)
            stage_info.append({"label": stage["label"], "frames": int(len(seg_p)), "ms": round(dt_ms, 2)})
            ctx_np = output.poses[n_f - MODEL_POSES_PER_TOKEN : n_f].numpy().copy()

        merged_poses = np.concatenate(all_poses, axis=0)
        merged_fc = np.concatenate(all_fc, axis=0)
        poses_52, trans, joints3d_22, rt_err = mb.soma_local_poses_to_smplh22(merged_poses, skel)
        assert rt_err < 1e-4

        out_npz = OUT_CAND_DIR / "sc_mb_attack_widesweep.npz"
        out_bvh = OUT_CAND_DIR / "sc_mb_attack_widesweep.bvh"
        np.savez_compressed(
            str(out_npz),
            poses=poses_52, trans=trans, joints3d=joints3d_22,
            fps=np.float32(MODEL_SAMPLE_RATE),
            joint_names=np.array(mb.SMPLH_BODY_NAMES, dtype=str),
            foot_contacts=merged_fc.astype(np.float32),
            source_engine=np.array(["motionbricks_soma_fp16"], dtype=str),
            source_skeleton=np.array(["somaskel77"], dtype=str),
        )
        mb.export_smplh_bvh(poses_52, trans, out_bvh, fps=MODEL_SAMPLE_RATE)
        metrics = mb.compute_metrics(joints3d_22, MODEL_SAMPLE_RATE)
        prov = {
            "monster": "SteleCantor",
            "attack": "A_SC_Attack_WideSweep",
            "engine": "NVIDIA MotionBricks v0.2.0 (MotionBricks-SOMA-RP-v1 FP16 TensorRT)",
            "commercial_clean": True,
            "eval_bvh_used": [],
            "total_gen_ms": round(sum(gen_ms), 2),
            "stages": stage_info,
            "roundtrip_max_err": float(f"{rt_err:.3e}"),
            **metrics,
        }
        (OUT_SRC_DIR / "provenance_attack1.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[MotionBricks Attack1 OK] {metrics['frames']}f ({metrics['duration_sec']:.2f}s) TRT={sum(gen_ms):.1f}ms rt={rt_err:.2e}", flush=True)


if __name__ == "__main__":
    main()
