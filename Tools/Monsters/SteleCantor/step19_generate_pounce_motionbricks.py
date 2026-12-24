"""Step 19: Generate genuine commercial-clean neural predator pounce motion base
using local RTX 3080 Ti NVIDIA MotionBricks FP16 (`MotionBricks-SOMA-RP-v1`)!
Generates an organic asymmetric quadruped-coil -> explosive staggered launch -> airborne pincer dive ->
straddle touchdown mount sequence (`sc_mb_pounce_eldritch.npz`) for Blender 5.1 eldritch horror sculpting."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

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


def main() -> None:
    OUT_CAND_DIR.mkdir(parents=True, exist_ok=True)
    wp.init()
    wp.set_device("cuda:0")
    skel = load_skeleton_from_usd(
        get_asset_file("human", "soma_base_skel_minimal_no_root.usd"),
        SOMA_SKELETON_PRIM_PATH,
    )
    builder = s6.SOMAPoseBuilder(skel)
    opts = TensorRTBuildOptions(enable_fp16=True)

    # SOMA coords: +X Left, +Y Up, +Z Forward
    idle_closed = s10.make_sc_base(
        hips_ypr=(0.0, 6.0, 0.0),
        chest_ypr=(0.0, 10.0, 0.0),
        head_ypr=(0.0, 2.0, 0.0),
        r_upper=(-0.34, -0.90, 0.22),
        r_lower=(-0.18, -0.82, 0.54),
        l_upper=(0.34, -0.90, 0.22),
        l_lower=(0.18, -0.82, 0.54),
        l_thigh=(0.12, -0.95, 0.24),
        l_shin=(0.10, -0.99, 0.04),
        r_thigh=(-0.12, -0.95, -0.20),
        r_shin=(-0.10, -0.98, -0.10),
    )

    stages = [
        # Stage 1: Asymmetric low spider-predator drop (right hand planted low, left arm cocked high back, twisted hips!)
        {
            "label": "asymmetric_spider_coil",
            "tokens": (8,),
            **s10.make_sc_base(
                root_xz=(-0.06, -0.08),
                hips_ypr=(-26.0, 34.0, -8.0),
                chest_ypr=(-18.0, 48.0, 10.0),
                head_ypr=(22.0, -44.0, 46.0),  # Broken-doll lateral head snap!
                # Right arm reaching down toward floor to brace weight like quadruped beast
                r_upper=(-0.44, -0.82, 0.36),
                r_lower=(-0.22, -0.92, 0.32),
                r_pole=(-0.8, 0.4, -0.4),
                # Left arm cocked twisted wide-high-back like praying mantis scythe!
                l_upper=(0.78, 0.24, -0.58),
                l_lower=(0.64, -0.32, -0.70),
                l_pole=(0.3, 0.9, -0.3),
                # Staggered predator crouch (left foot braced fwd, right cocked deep back!)
                l_thigh=(0.32, -0.46, 0.82),
                l_shin=(0.16, -0.96, -0.22),
                r_thigh=(-0.30, -0.58, 0.76),
                r_shin=(-0.18, -0.82, -0.54),
                l_foot_yaw=24.0, r_foot_yaw=-18.0,
            ),
        },
        # Stage 2: Violent asymmetric takeoff spring & mid-air serpentine corkscrew dive!
        {
            "label": "corkscrew_air_leap",
            "tokens": (7,),
            **s10.make_sc_base(
                root_xz=(0.04, 1.35),
                hips_ypr=(18.0, 48.0, 12.0),
                chest_ypr=(-14.0, 32.0, -14.0),
                head_ypr=(8.0, -36.0, -34.0),
                # Right arm spears forward-low hooking toward prey's left shoulder
                r_upper=(-0.18, -0.05, 0.98),
                r_lower=(-0.08, -0.14, 0.98),
                r_pole=(-0.6, 0.7, 0.2),
                # Left arm flares wider & higher swooping like mantis claw!
                l_upper=(0.48, 0.22, 0.85),
                l_lower=(0.24, -0.04, 0.97),
                l_pole=(0.7, 0.6, 0.2),
                # Asymmetric scissoring predator legs (L knee driven high, R leg trailing taut behind!)
                l_thigh=(0.28, -0.28, 0.92),
                l_shin=(0.14, -0.78, -0.60),
                r_thigh=(-0.22, -0.56, -0.80),
                r_shin=(-0.16, -0.84, -0.52),
                l_foot_yaw=14.0, r_foot_yaw=-12.0,
            ),
        },
        # Stage 3: Touchdown asymmetric spider-straddle slam!
        {
            "label": "straddle_pin_slam",
            "tokens": (7,),
            **s10.make_sc_base(
                root_xz=(0.0, 2.25),
                hips_ypr=(-10.0, 40.0, 8.0),
                chest_ypr=(8.0, 44.0, -6.0),
                head_ypr=(0.0, -28.0, 24.0),
                r_upper=(-0.38, -0.68, 0.62),
                r_lower=(-0.18, -0.86, 0.48),
                r_pole=(-0.85, 0.35, -0.35),
                l_upper=(0.42, -0.64, 0.64),
                l_lower=(0.20, -0.84, 0.50),
                l_pole=(0.85, 0.35, -0.35),
                l_thigh=(0.46, -0.42, 0.78),
                l_shin=(0.24, -0.94, -0.24),
                r_thigh=(-0.44, -0.52, 0.72),
                r_shin=(-0.22, -0.92, -0.32),
                l_foot_yaw=28.0, r_foot_yaw=-26.0,
            ),
        },
    ]

    with MotionBricksSOMAEngine(SOMA_N1_FP16_ONNX_PATH, build_options=opts) as engine, wp.ScopedStream(engine.stream):
        context = engine.create_input(skel)
        target = engine.create_input(skel)
        output = engine.create_output(skel)

        base_p = s10.build_pose_grounded(builder, idle_closed)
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

        out_npz = OUT_CAND_DIR / "sc_mb_pounce_eldritch.npz"
        out_bvh = OUT_CAND_DIR / "sc_mb_pounce_eldritch.bvh"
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
            "attack": "A_SC_Pounce_Eldritch_Suite",
            "engine": "NVIDIA MotionBricks v0.2.0 (MotionBricks-SOMA-RP-v1 FP16 TensorRT)",
            "commercial_clean": True,
            "eval_bvh_used": [],
            "total_gen_ms": round(sum(gen_ms), 2),
            "stages": stage_info,
            "roundtrip_max_err": float(f"{rt_err:.3e}"),
            **metrics,
        }
        (OUT_SRC_DIR / "provenance_pounce_eldritch.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[MotionBricks Eldritch Pounce OK] {metrics['frames']}f ({metrics['duration_sec']:.2f}s) TRT={sum(gen_ms):.1f}ms rt={rt_err:.2e} stages={stage_info}", flush=True)


if __name__ == "__main__":
    main()
