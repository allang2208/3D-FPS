"""Step 13: Generate 4 Commercial-Clean 「举手砸地 AOE (Overhead Ground Slam)」 Attack Candidates
for ChainWatcher using Local NVIDIA MotionBricks v0.2.0 (SOMA FP16 TensorRT on RTX 3080 Ti).

Commercial License Guarantee:
  - Uses NVIDIA MotionBricks SOMA model (NVIDIA Open Model Agreement, commercial OK).
  - ZERO evaluation-only NVIDIA demo BVH files are loaded!
  - Starts & ends from our unified commercial MotionBricks `cw_mb_idle.npz`.
  - 4 distinct heavy-giant overhead ground-slam choreographies (double-fist symmetric crush,
    right-dominant lantern-crusher slam, wide sumo earthquake smash, and forward-lunge breaker).

Outputs (WORKFLOW.md §4.1):
  - Raw .npz / .bvh / provenance.json:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/MotionBricks_GroundSlam_20261217/
  - Multi-variant skeleton preview sheet & GIF:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/MotionBricks_GroundSlam_20261217/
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
OUT_SRC_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\MotionBricks_GroundSlam_20261217")
OUT_CAND_DIR = OUT_SRC_DIR / "Candidates"
OUT_REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\MotionBricks_GroundSlam_20261217")


def get_ground_slam_variants() -> List[Dict[str, Any]]:
    # SOMA world axes: +X = Left, -X = Right, +Y = Up, +Z = Forward
    return [
        {
            "name": "cw_atk_ground_slam_v01",
            "title": "v01 双臂前弧高举重锤砸地（前收蓄势→前弧举过头顶仰胸→深蹲垂直爆砸→震地压制起身）",
            "stages": [
                {
                    "label": "pre_coil",
                    "tokens": (6,),
                    "root_xz": (0.00, -0.06),
                    "hips_ypr":  (0, 14, 0),
                    "chest_ypr": (0, 24, 0),
                    "head_ypr":  (0, 8, 0),
                    # Arms gather FORWARD-LOW in front of knees (sets pure sagittal forward-arc plane!)
                    "r_upper": (-0.26, -0.72, 0.64),
                    "r_lower": (-0.16, -0.40, 0.90),
                    "r_pole":  (-0.3, -0.6, 0.7),
                    "l_upper": (0.26, -0.72, 0.64),
                    "l_lower": (0.16, -0.40, 0.90),
                    "l_pole":  (0.3, -0.6, 0.7),
                    "l_thigh": (0.28, -0.70, 0.66),
                    "l_shin":  (0.16, -0.97, 0.16),
                    "r_thigh": (-0.28, -0.70, 0.66),
                    "r_shin":  (-0.16, -0.97, 0.16),
                    "l_foot_yaw": 12.0,
                    "r_foot_yaw": -12.0,
                },
                {
                    "label": "raise_apex",
                    "tokens": (9,),
                    "root_xz": (0.00, -0.04),
                    "hips_ypr":  (0, -8, 0),
                    "chest_ypr": (0, -20, 0),
                    "head_ypr":  (0, 16, 0),
                    "r_sh_roll": 20.0,
                    "l_sh_roll": -20.0,
                    # Both arms heave high FORWARD-OVERHEAD (strong +Z forward component -> zero sideways T-pose!)
                    "r_upper": (-0.24, 0.76, 0.60),
                    "r_lower": (-0.14, 0.86, 0.49),
                    "r_pole":  (-0.3, -0.2, 0.9),
                    "l_upper": (0.24, 0.76, 0.60),
                    "l_lower": (0.14, 0.86, 0.49),
                    "l_pole":  (0.3, -0.2, 0.9),
                    "l_thigh": (0.22, -0.92, 0.32),
                    "l_shin":  (0.12, -0.99, 0.08),
                    "r_thigh": (-0.22, -0.92, 0.32),
                    "r_shin":  (-0.12, -0.99, 0.08),
                    "l_foot_yaw": 14.0,
                    "r_foot_yaw": -14.0,
                },
                {
                    "label": "impact_slam",
                    "tokens": (6,),
                    "root_xz": (0.00, 0.18),
                    "hips_ypr":  (0, 36, 0),
                    "chest_ypr": (0, 58, 0),
                    "head_ypr":  (0, 26, 0),
                    # Both fists & 6-lantern shackle SMASH straight down-forward into the earth!
                    "r_upper": (-0.22, -0.76, 0.61),
                    "r_lower": (-0.14, -0.88, 0.45),
                    "r_pole":  (-0.3, 0.1, 0.9),
                    "l_upper": (0.22, -0.76, 0.61),
                    "l_lower": (0.14, -0.88, 0.45),
                    "l_pole":  (0.3, 0.1, 0.9),
                    "l_thigh": (0.36, -0.44, 0.82),
                    "l_shin":  (0.20, -0.96, -0.18),
                    "r_thigh": (-0.36, -0.44, 0.82),
                    "r_shin":  (-0.20, -0.96, -0.18),
                    "l_foot_yaw": 16.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "crater_hold",
                    "tokens": (6,),
                    "root_xz": (0.00, 0.18),
                    "hips_ypr":  (0, 30, 0),
                    "chest_ypr": (0, 50, 0),
                    "head_ypr":  (0, 18, 0),
                    "r_upper": (-0.26, -0.78, 0.57),
                    "r_lower": (-0.18, -0.86, 0.48),
                    "r_pole":  (-0.3, 0.1, 0.9),
                    "l_upper": (0.26, -0.78, 0.57),
                    "l_lower": (0.18, -0.86, 0.48),
                    "l_pole":  (0.3, 0.1, 0.9),
                    "l_thigh": (0.34, -0.50, 0.79),
                    "l_shin":  (0.18, -0.97, -0.14),
                    "r_thigh": (-0.34, -0.50, 0.79),
                    "r_shin":  (-0.18, -0.97, -0.14),
                    "l_foot_yaw": 16.0,
                    "r_foot_yaw": -16.0,
                },
                {"label": "recover", "tokens": (8,), "to_idle": True},
            ],
        },
        {
            "name": "cw_atk_ground_slam_v02",
            "title": "v02 右灯凌空压顶重砸（前弓蓄力→右高左辅前弧举顶→爆发斜劈砸地→沉重起身）",
            "stages": [
                {
                    "label": "pre_coil",
                    "tokens": (6,),
                    "root_xz": (-0.03, -0.06),
                    "hips_ypr":  (-10, 14, -2),
                    "chest_ypr": (-16, 24, -3),
                    "head_ypr":  (4, 8, 1),
                    "r_upper": (-0.34, -0.68, 0.65),
                    "r_lower": (-0.22, -0.34, 0.91),
                    "r_pole":  (-0.3, -0.6, 0.7),
                    "l_upper": (0.26, -0.72, 0.64),
                    "l_lower": (0.16, -0.40, 0.90),
                    "l_pole":  (0.3, -0.6, 0.7),
                    "l_thigh": (0.26, -0.72, 0.64),
                    "l_shin":  (0.16, -0.97, 0.16),
                    "r_thigh": (-0.30, -0.74, 0.60),
                    "r_shin":  (-0.18, -0.96, 0.18),
                    "l_foot_yaw": 12.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "raise_apex",
                    "tokens": (9,),
                    "root_xz": (-0.03, -0.04),
                    "hips_ypr":  (-12, -8, -3),
                    "chest_ypr": (-18, -20, -4),
                    "head_ypr":  (6, 14, 2),
                    "r_sh_roll": 22.0,
                    "l_sh_roll": -16.0,
                    "r_upper": (-0.28, 0.80, 0.53),
                    "r_lower": (-0.18, 0.88, 0.44),
                    "r_pole":  (-0.3, -0.2, 0.9),
                    "l_upper": (0.26, 0.64, 0.72),
                    "l_lower": (0.14, 0.82, 0.55),
                    "l_pole":  (0.3, -0.2, 0.9),
                    "l_thigh": (0.22, -0.92, 0.32),
                    "l_shin":  (0.14, -0.98, 0.10),
                    "r_thigh": (-0.24, -0.92, 0.30),
                    "r_shin":  (-0.14, -0.98, 0.10),
                    "l_foot_yaw": 12.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "impact_slam",
                    "tokens": (6,),
                    "root_xz": (0.03, 0.20),
                    "hips_ypr":  (8, 36, 2),
                    "chest_ypr": (14, 56, 3),
                    "head_ypr":  (-4, 24, -1),
                    "r_upper": (-0.16, -0.78, 0.60),
                    "r_lower": (-0.10, -0.88, 0.46),
                    "r_pole":  (-0.3, 0.1, 0.9),
                    "l_upper": (0.28, -0.74, 0.61),
                    "l_lower": (0.20, -0.86, 0.47),
                    "l_pole":  (0.3, 0.1, 0.9),
                    "l_thigh": (0.34, -0.44, 0.83),
                    "l_shin":  (0.18, -0.96, -0.20),
                    "r_thigh": (-0.36, -0.50, 0.79),
                    "r_shin":  (-0.20, -0.96, -0.16),
                    "l_foot_yaw": 14.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "crater_hold",
                    "tokens": (6,),
                    "root_xz": (0.03, 0.20),
                    "hips_ypr":  (5, 28, 1),
                    "chest_ypr": (9, 48, 2),
                    "head_ypr":  (-2, 18, -1),
                    "r_upper": (-0.20, -0.78, 0.59),
                    "r_lower": (-0.14, -0.88, 0.45),
                    "r_pole":  (-0.3, 0.1, 0.9),
                    "l_upper": (0.30, -0.76, 0.58),
                    "l_lower": (0.22, -0.86, 0.46),
                    "l_pole":  (0.3, 0.1, 0.9),
                    "l_thigh": (0.34, -0.52, 0.78),
                    "l_shin":  (0.18, -0.97, -0.14),
                    "r_thigh": (-0.34, -0.54, 0.77),
                    "r_shin":  (-0.18, -0.97, -0.12),
                    "l_foot_yaw": 14.0,
                    "r_foot_yaw": -16.0,
                },
                {"label": "recover", "tokens": (8,), "to_idle": True},
            ],
        },
        {
            "name": "cw_atk_ground_slam_v03",
            "title": "v03 宽步深蓄震地重锤（极深下蹲前收→高举悬停→全力双拳贯地）",
            "stages": [
                {
                    "label": "pre_coil",
                    "tokens": (6,),
                    "root_xz": (0.00, -0.06),
                    "hips_ypr":  (0, 18, 0),
                    "chest_ypr": (0, 28, 0),
                    "head_ypr":  (0, 10, 0),
                    "r_upper": (-0.24, -0.68, 0.69),
                    "r_lower": (-0.14, -0.32, 0.94),
                    "r_pole":  (-0.3, -0.6, 0.7),
                    "l_upper": (0.24, -0.68, 0.69),
                    "l_lower": (0.14, -0.32, 0.94),
                    "l_pole":  (0.3, -0.6, 0.7),
                    "l_thigh": (0.32, -0.58, 0.75),
                    "l_shin":  (0.18, -0.98, 0.08),
                    "r_thigh": (-0.32, -0.58, 0.75),
                    "r_shin":  (-0.18, -0.98, 0.08),
                    "l_foot_yaw": 16.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "raise_apex",
                    "tokens": (10,),
                    "root_xz": (0.00, -0.04),
                    "hips_ypr":  (0, -10, 0),
                    "chest_ypr": (0, -24, 0),
                    "head_ypr":  (0, 16, 0),
                    "r_sh_roll": 22.0,
                    "l_sh_roll": -22.0,
                    "r_upper": (-0.20, 0.78, 0.59),
                    "r_lower": (-0.12, 0.86, 0.49),
                    "r_pole":  (-0.3, -0.2, 0.9),
                    "l_upper": (0.20, 0.78, 0.59),
                    "l_lower": (0.12, 0.86, 0.49),
                    "l_pole":  (0.3, -0.2, 0.9),
                    "l_thigh": (0.24, -0.92, 0.30),
                    "l_shin":  (0.14, -0.99, 0.06),
                    "r_thigh": (-0.24, -0.92, 0.30),
                    "r_shin":  (-0.14, -0.99, 0.06),
                    "l_foot_yaw": 16.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "impact_slam",
                    "tokens": (6,),
                    "root_xz": (0.00, 0.16),
                    "hips_ypr":  (0, 38, 0),
                    "chest_ypr": (0, 62, 0),
                    "head_ypr":  (0, 28, 0),
                    "r_upper": (-0.20, -0.78, 0.59),
                    "r_lower": (-0.12, -0.88, 0.46),
                    "r_pole":  (-0.3, 0.1, 0.9),
                    "l_upper": (0.20, -0.78, 0.59),
                    "l_lower": (0.12, -0.88, 0.46),
                    "l_pole":  (0.3, 0.1, 0.9),
                    "l_thigh": (0.38, -0.42, 0.82),
                    "l_shin":  (0.20, -0.95, -0.20),
                    "r_thigh": (-0.38, -0.42, 0.82),
                    "r_shin":  (-0.20, -0.95, -0.20),
                    "l_foot_yaw": 18.0,
                    "r_foot_yaw": -18.0,
                },
                {
                    "label": "crater_hold",
                    "tokens": (6,),
                    "root_xz": (0.00, 0.16),
                    "hips_ypr":  (0, 30, 0),
                    "chest_ypr": (0, 50, 0),
                    "head_ypr":  (0, 20, 0),
                    "r_upper": (-0.24, -0.78, 0.58),
                    "r_lower": (-0.16, -0.88, 0.45),
                    "r_pole":  (-0.3, 0.1, 0.9),
                    "l_upper": (0.24, -0.78, 0.58),
                    "l_lower": (0.16, -0.88, 0.45),
                    "l_pole":  (0.3, 0.1, 0.9),
                    "l_thigh": (0.36, -0.48, 0.80),
                    "l_shin":  (0.20, -0.96, -0.18),
                    "r_thigh": (-0.36, -0.48, 0.80),
                    "r_shin":  (-0.20, -0.96, -0.18),
                    "l_foot_yaw": 18.0,
                    "r_foot_yaw": -18.0,
                },
                {"label": "recover", "tokens": (8,), "to_idle": True},
            ],
        },
        {
            "name": "cw_atk_ground_slam_v04",
            "title": "v04 前踏步猛砸震荡波（左步前跨前弧高举→重步压进爆裂砸地→稳重心回拉）",
            "stages": [
                {
                    "label": "pre_coil",
                    "tokens": (6,),
                    "root_xz": (0.00, -0.04),
                    "hips_ypr":  (4, 14, 1),
                    "chest_ypr": (6, 22, 2),
                    "head_ypr":  (0, 8, 0),
                    "r_upper": (-0.26, -0.70, 0.66),
                    "r_lower": (-0.16, -0.36, 0.92),
                    "r_pole":  (-0.3, -0.6, 0.7),
                    "l_upper": (0.26, -0.70, 0.66),
                    "l_lower": (0.16, -0.36, 0.92),
                    "l_pole":  (0.3, -0.6, 0.7),
                    "l_thigh": (0.24, -0.72, 0.65),
                    "l_shin":  (0.14, -0.97, 0.16),
                    "r_thigh": (-0.28, -0.76, -0.58),
                    "r_shin":  (-0.18, -0.94, -0.28),
                    "l_foot_yaw": 10.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "raise_apex",
                    "tokens": (9,),
                    "root_xz": (0.02, 0.08),
                    "hips_ypr":  (-6, -8, -2),
                    "chest_ypr": (-10, -18, -3),
                    "head_ypr":  (4, 14, 0),
                    "r_sh_roll": 20.0,
                    "l_sh_roll": -18.0,
                    "r_upper": (-0.24, 0.76, 0.60),
                    "r_lower": (-0.14, 0.86, 0.49),
                    "r_pole":  (-0.3, -0.2, 0.9),
                    "l_upper": (0.24, 0.76, 0.60),
                    "l_lower": (0.14, 0.86, 0.49),
                    "l_pole":  (0.3, -0.2, 0.9),
                    "l_thigh": (0.20, -0.86, 0.47),
                    "l_shin":  (0.12, -0.99, 0.08),
                    "r_thigh": (-0.24, -0.88, -0.41),
                    "r_shin":  (-0.16, -0.94, -0.30),
                    "l_foot_yaw": 10.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "impact_slam",
                    "tokens": (6,),
                    "root_xz": (0.00, 0.24),
                    "hips_ypr":  (4, 34, 2),
                    "chest_ypr": (6, 56, 2),
                    "head_ypr":  (0, 26, 0),
                    "r_upper": (-0.22, -0.76, 0.61),
                    "r_lower": (-0.14, -0.88, 0.45),
                    "r_pole":  (-0.3, 0.1, 0.9),
                    "l_upper": (0.22, -0.76, 0.61),
                    "l_lower": (0.14, -0.88, 0.45),
                    "l_pole":  (0.3, 0.1, 0.9),
                    "l_thigh": (0.26, -0.48, 0.84),
                    "l_shin":  (0.14, -0.98, -0.14),
                    "r_thigh": (-0.30, -0.68, -0.67),
                    "r_shin":  (-0.20, -0.84, -0.50),
                    "l_foot_yaw": 10.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "crater_hold",
                    "tokens": (6,),
                    "root_xz": (0.00, 0.24),
                    "hips_ypr":  (2, 28, 1),
                    "chest_ypr": (4, 48, 1),
                    "head_ypr":  (0, 20, 0),
                    "r_upper": (-0.26, -0.78, 0.57),
                    "r_lower": (-0.18, -0.86, 0.48),
                    "r_pole":  (-0.3, 0.1, 0.9),
                    "l_upper": (0.26, -0.78, 0.57),
                    "l_lower": (0.18, -0.86, 0.48),
                    "l_pole":  (0.3, 0.1, 0.9),
                    "l_thigh": (0.26, -0.54, 0.80),
                    "l_shin":  (0.14, -0.98, -0.12),
                    "r_thigh": (-0.30, -0.72, -0.63),
                    "r_shin":  (-0.20, -0.88, -0.43),
                    "l_foot_yaw": 10.0,
                    "r_foot_yaw": -16.0,
                },
                {"label": "recover", "tokens": (8,), "to_idle": True},
            ],
        },
    ]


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
    variants = get_ground_slam_variants()

    provenance_items: List[Dict[str, Any]] = []
    variant_records: List[Dict[str, Any]] = []

    with MotionBricksSOMAEngine(SOMA_N1_FP16_ONNX_PATH, build_options=opts) as engine, wp.ScopedStream(engine.stream):
        context = engine.create_input(skel)
        target = engine.create_input(skel)
        output = engine.create_output(skel)

        for v_idx, vspec in enumerate(variants, start=1):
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

            # Vertical smash telemetry (peak overhead height + peak downward slam speed!)
            wr_r = joints3d_22[:, 21, :]  # R_Wrist (Y-up in meters)
            wr_l = joints3d_22[:, 20, :]  # L_Wrist
            pel  = joints3d_22[:, 0, :]
            peak_raise_y = round(float(max(np.max(wr_r[:, 1]), np.max(wr_l[:, 1]))), 3)
            min_slam_y   = round(float(min(np.min(wr_r[:, 1]), np.min(wr_l[:, 1]))), 3)
            pel_drop_m   = round(float(np.max(pel[:, 1]) - np.min(pel[:, 1])), 3)
            vy_r = np.diff(wr_r[:, 1]) * MODEL_SAMPLE_RATE
            peak_down_mps = round(float(-np.min(vy_r)), 2)
            impact_f = int(np.argmin(wr_r[:, 1]))

            item = {
                "variant_index": v_idx,
                "name": vspec["name"],
                "title": vspec["title"],
                "npz_path": str(out_npz),
                "bvh_path": str(out_bvh),
                "gen_ms_per_stage": gen_ms,
                "total_gen_ms": round(sum(gen_ms), 2),
                "stages": stage_frames,
                "roundtrip_max_err": float(f"{rt_err:.3e}"),
                "peak_raise_wrist_y_m": peak_raise_y,
                "min_slam_wrist_y_m": min_slam_y,
                "pelvis_vertical_drop_m": pel_drop_m,
                "peak_downward_speed_mps": peak_down_mps,
                "impact_frame_30fps": impact_f,
                "impact_sec": round(impact_f / float(MODEL_SAMPLE_RATE), 3),
                **metrics,
            }
            provenance_items.append(item)
            variant_records.append({
                "name": vspec["name"],
                "title": vspec["title"],
                "joints3d": joints3d_22,
                "foot_contacts": merged_fc,
                "fps": float(MODEL_SAMPLE_RATE),
                "gen_ms": gen_ms,
            })
            print(
                f"[MotionBricks OK] {vspec['name']}: {metrics['frames']}f ({metrics['duration_sec']}s), "
                f"TRT={sum(gen_ms):.1f}ms, raiseY={peak_raise_y}m -> slamY={min_slam_y}m, "
                f"pelDrop={pel_drop_m}m, downSpd={peak_down_mps}m/s @ f{impact_f} ({impact_f/30.0:.2f}s), "
                f"slide={metrics['foot_slide_cm_s']}cm/s, rt_err={rt_err:.2e}",
                flush=True,
            )

    sheet_path, gif_path = s6.render_preview_sheet_and_gif(variant_records, OUT_REV_DIR)
    # Rename generic whip filename if s6 wrote a fixed name
    target_sheet = OUT_REV_DIR / "PREVIEW_cw_atk_ground_slam_sheet.png"
    target_gif   = OUT_REV_DIR / "PREVIEW_cw_atk_ground_slam.gif"
    if Path(sheet_path).exists() and Path(sheet_path) != target_sheet:
        Path(sheet_path).replace(target_sheet)
        sheet_path = target_sheet
    if Path(gif_path).exists() and Path(gif_path) != target_gif:
        Path(gif_path).replace(target_gif)
        gif_path = target_gif

    prov = {
        "monster": "ChainWatcher",
        "attack": "GroundSlamAOE",
        "engine": "NVIDIA MotionBricks v0.2.0 (MotionBricks-SOMA-RP-v1 FP16 TensorRT)",
        "license": "NVIDIA Open Model Agreement (commercial OK; 0 demo BVHs used)",
        "context_source": str(IDLE_SRC_NPZ),
        "preview_sheet": str(sheet_path),
        "preview_gif": str(gif_path),
        "candidates": provenance_items,
    }
    (OUT_SRC_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_REV_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[DONE] Sheet: {sheet_path}\n[DONE] GIF:   {gif_path}", flush=True)


if __name__ == "__main__":
    main()
