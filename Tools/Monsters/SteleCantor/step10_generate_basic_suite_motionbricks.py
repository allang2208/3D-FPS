"""Step 10: Generate ALL 9 Basic State-Machine Motions for SK_SteleCantor (340cm WhisperGarden Lord)
using Local NVIDIA MotionBricks v0.2.0 (`MotionBricks-SOMA-RP-v1` FP16 TensorRT on RTX 3080 Ti):
  1. Idle_Closed  (3.2s looming veiled marble statue breathing + eerie head-listen twitch)
  2. Idle_Open    (2.6s predatory split-skull stalker breathing & poised claws)
  3. Walk         (looming solemn tall oracle patrol stride, upright poise)
  4. Chase        (predatory forward-leaning high-knee sprint, strong contrast vs Walk)
  5. Knockdown    (heavy explosive knockback launch -> supine crash slam -> downed sprawl)
  6. GetUp        (1:1 chained from Knockdown final 4 frames -> hand-plant spider push-up -> standing)
  7. HitReact     (sharp explosive 0.65s chest/head recoil flinch -> athletic recovery)
  8. Stun_Loop    (continuous dizzy posture-broken vertigo sway clutching split head & chest chasm)
  9. Death        (colossal power-loss knee buckle -> heavy sideways-back collapse -> limp floor rest)

Commercial License Guarantee:
  - 100% NVIDIA MotionBricks SOMA model (NVIDIA Open Model Agreement, commercial OK).
  - ZERO NVIDIA evaluation-only demo BVH files loaded (`eval_bvh_used: []`).
  - All starting contexts & stage targets are analytically built in SOMA Y-up (+Z fwd, +X left).
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

MOTIONBRICKS_ROOT = Path(os.environ.get("MOTIONBRICKS_ROOT", r"E:\Tools\motionbricks"))
PIPELINE_DIR      = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
CW_TOOLS_DIR      = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
for p in (str(MOTIONBRICKS_ROOT), str(PIPELINE_DIR), str(CW_TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

# Reuse cached TensorRT FP16 engine in E:\Tools\motionbricks\.trt-cache instantaneously!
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

OUT_SRC_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\MotionBricks_BasicSuite_20261224")
OUT_CAND_DIR = OUT_SRC_DIR / "Candidates"
OUT_REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\HedgeMaze\20261224-SteleCantor-BasicAnims-V1")


def build_pose_grounded(builder: s6.SOMAPoseBuilder, spec: Dict[str, Any]) -> np.ndarray:
    """Build world-space SOMA-77 pose with optional whole-body floor grounding for supine/crouch poses."""
    pose = s6.build_world_combat_pose(builder, spec)
    if not spec.get("ground_all_body", False):
        return pose

    R_loc = mb.quat_xyzw_to_rotmat(pose[:, 3:7])
    P_loc = pose[:, :3].astype(np.float64)
    P_w = np.zeros((builder.J, 3), dtype=np.float64)
    R_w = np.zeros((builder.J, 3, 3), dtype=np.float64)
    for j in range(builder.J):
        p = int(builder.parents[j])
        if p < 0:
            R_w[j] = R_loc[j]
            P_w[j] = P_loc[j]
        else:
            R_w[j] = R_w[p] @ R_loc[j]
            P_w[j] = P_w[p] + R_w[p] @ P_loc[j]
    body_names = (
        "Hips", "Spine1", "Spine2", "Chest", "Head",
        "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftHand", "RightHand",
    )
    idxs = [builder.name_to_idx[n] for n in body_names if n in builder.name_to_idx]
    min_y = float(min(P_w[i, 1] for i in idxs))
    target_min_y = float(spec.get("target_min_y", 0.10))
    pose[0, 1] = np.float32(float(pose[0, 1]) + (target_min_y - min_y))
    return pose


# ==============================================================================
# Canonical Tall Towering 340cm Oracle Anchor (`SC_IDLE_BASE`)
# SOMA Y-up: +X Left, +Y Up, +Z Forward; +pitch_x = forward lean, -pitch_x = back lean
# ==============================================================================
def make_sc_base(
    root_xz: Tuple[float, float] = (0.0, 0.0),
    hips_ypr: Tuple[float, float, float] = (0.0, 4.0, 0.0),
    chest_ypr: Tuple[float, float, float] = (0.0, 8.0, 0.0),
    head_ypr: Tuple[float, float, float] = (0.0, 2.0, 0.0),
    r_upper=(-0.28, -0.94, 0.16),
    r_lower=(-0.18, -0.88, 0.44),
    l_upper=(0.28, -0.94, 0.16),
    l_lower=(0.18, -0.88, 0.44),
    l_thigh=(0.10, -0.98, 0.14),
    l_shin=(0.08, -0.99, 0.04),
    r_thigh=(-0.10, -0.98, -0.10),
    r_shin=(-0.08, -0.99, -0.06),
    l_foot_yaw: float = 8.0,
    r_foot_yaw: float = -8.0,
    **extra,
) -> Dict[str, Any]:
    d: Dict[str, Any] = {
        "root_xz": root_xz,
        "hips_ypr": hips_ypr,
        "chest_ypr": chest_ypr,
        "head_ypr": head_ypr,
        "r_upper": r_upper,
        "r_lower": r_lower,
        "r_pole": (0.20, 0.10, 1.0),
        "l_upper": l_upper,
        "l_lower": l_lower,
        "l_pole": (-0.20, 0.10, 1.0),
        "l_thigh": l_thigh,
        "l_shin": l_shin,
        "r_thigh": r_thigh,
        "r_shin": r_shin,
        "l_foot_yaw": l_foot_yaw,
        "r_foot_yaw": r_foot_yaw,
    }
    d.update(extra)
    return d


def get_basic_suite_specs() -> List[Dict[str, Any]]:
    idle_closed = make_sc_base(
        hips_ypr=(0.0, 2.0, 0.0),
        chest_ypr=(0.0, 5.0, 0.0),
        head_ypr=(0.0, 2.0, 0.0),
        r_upper=(-0.22, -0.96, 0.12),
        r_lower=(-0.16, -0.92, 0.34),
        l_upper=(0.22, -0.96, 0.12),
        l_lower=(0.16, -0.92, 0.34),
        l_thigh=(0.09, -0.99, 0.08),
        l_shin=(0.08, -0.99, 0.02),
        r_thigh=(-0.09, -0.99, -0.06),
        r_shin=(-0.08, -0.99, -0.04),
    )

    idle_open = make_sc_base(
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

    # ── WALK: Tall looming solemn oracle patrol (0.50m SOMA half-steps, graceful eerie long strides)
    def walk_r_contact(z_m: float) -> Dict[str, Any]:
        return make_sc_base(
            root_xz=(-0.04, z_m),
            hips_ypr=(8.0, 5.0, -2.5),
            chest_ypr=(-7.0, 9.0, 2.5),
            head_ypr=(3.0, 2.0, 2.0),
            r_upper=(-0.24, -0.93, -0.26),
            r_lower=(-0.18, -0.94, -0.04),
            l_upper=(0.24, -0.91, 0.32),
            l_lower=(0.16, -0.80, 0.56),
            r_thigh=(-0.10, -0.86, 0.48),
            r_shin=(-0.08, -0.95, 0.28),
            l_thigh=(0.11, -0.90, -0.42),
            l_shin=(0.09, -0.86, -0.48),
            l_foot_yaw=5.0, r_foot_yaw=-5.0,
        )

    def walk_r_passing(z_m: float) -> Dict[str, Any]:
        return make_sc_base(
            root_xz=(-0.05, z_m),
            hips_ypr=(1.0, 4.0, -3.5),
            chest_ypr=(-1.0, 8.0, 3.0),
            head_ypr=(0.0, 1.0, 0.0),
            r_upper=(-0.24, -0.96, 0.05),
            r_lower=(-0.18, -0.92, 0.30),
            l_upper=(0.24, -0.96, 0.08),
            l_lower=(0.18, -0.90, 0.35),
            r_thigh=(-0.09, -0.98, 0.12),
            r_shin=(-0.08, -0.99, -0.04),
            l_thigh=(0.12, -0.78, 0.60),
            l_shin=(0.10, -0.88, -0.44),
            l_foot_yaw=5.0, r_foot_yaw=-5.0,
        )

    def walk_l_contact(z_m: float) -> Dict[str, Any]:
        return make_sc_base(
            root_xz=(0.04, z_m),
            hips_ypr=(-8.0, 5.0, 2.5),
            chest_ypr=(7.0, 9.0, -2.5),
            head_ypr=(-3.0, 2.0, -2.0),
            l_upper=(0.24, -0.93, -0.26),
            l_lower=(0.18, -0.94, -0.04),
            r_upper=(-0.24, -0.91, 0.32),
            r_lower=(-0.16, -0.80, 0.56),
            l_thigh=(0.10, -0.86, 0.48),
            l_shin=(0.08, -0.95, 0.28),
            r_thigh=(-0.11, -0.90, -0.42),
            r_shin=(-0.09, -0.86, -0.48),
            l_foot_yaw=5.0, r_foot_yaw=-5.0,
        )

    def walk_l_passing(z_m: float) -> Dict[str, Any]:
        return make_sc_base(
            root_xz=(0.05, z_m),
            hips_ypr=(-1.0, 4.0, 3.5),
            chest_ypr=(1.0, 8.0, -3.0),
            head_ypr=(0.0, 1.0, 0.0),
            l_upper=(0.24, -0.96, 0.05),
            l_lower=(0.18, -0.92, 0.30),
            r_upper=(-0.24, -0.96, 0.08),
            r_lower=(-0.18, -0.90, 0.35),
            l_thigh=(0.09, -0.98, 0.12),
            l_shin=(0.08, -0.99, -0.04),
            r_thigh=(-0.12, -0.78, 0.60),
            r_shin=(-0.10, -0.88, -0.44),
            l_foot_yaw=5.0, r_foot_yaw=-5.0,
        )

    # ── CHASE: Predatory forward-leaning high-knee sprint (0.86m half-steps, strong visual break from Walk!)
    def chase_r_contact(z_m: float) -> Dict[str, Any]:
        return make_sc_base(
            root_xz=(-0.05, z_m),
            hips_ypr=(12.0, 15.0, -3.0),
            chest_ypr=(-11.0, 26.0, 3.0),
            head_ypr=(0.0, -4.0, 0.0),
            r_upper=(-0.36, -0.78, -0.48),
            r_lower=(-0.26, -0.92, 0.22),
            l_upper=(0.28, -0.68, 0.66),
            l_lower=(0.10, 0.28, 0.95),
            r_thigh=(-0.14, -0.62, 0.77),
            r_shin=(-0.11, -0.92, 0.38),
            l_thigh=(0.15, -0.68, -0.71),
            l_shin=(0.12, -0.52, -0.84),
            l_foot_yaw=6.0, r_foot_yaw=-6.0,
        )

    def chase_r_passing(z_m: float) -> Dict[str, Any]:
        return make_sc_base(
            root_xz=(-0.06, z_m),
            hips_ypr=(2.0, 14.0, -4.0),
            chest_ypr=(-2.0, 25.0, 4.0),
            head_ypr=(0.0, -4.0, 0.0),
            r_upper=(-0.34, -0.90, 0.14),
            r_lower=(-0.22, -0.68, 0.68),
            l_upper=(0.30, -0.88, 0.34),
            l_lower=(0.16, -0.22, 0.96),
            r_thigh=(-0.12, -0.92, 0.34),
            r_shin=(-0.10, -0.98, -0.14),
            l_thigh=(0.16, -0.46, 0.87),
            l_shin=(0.13, -0.72, -0.68),
            l_foot_yaw=6.0, r_foot_yaw=-5.0,
        )

    def chase_l_contact(z_m: float) -> Dict[str, Any]:
        return make_sc_base(
            root_xz=(0.05, z_m),
            hips_ypr=(-12.0, 15.0, 3.0),
            chest_ypr=(11.0, 26.0, -3.0),
            head_ypr=(0.0, -4.0, 0.0),
            l_upper=(0.36, -0.78, -0.48),
            l_lower=(0.26, -0.92, 0.22),
            r_upper=(-0.28, -0.68, 0.66),
            r_lower=(-0.10, 0.28, 0.95),
            l_thigh=(0.14, -0.62, 0.77),
            l_shin=(0.11, -0.92, 0.38),
            r_thigh=(-0.15, -0.68, -0.71),
            r_shin=(-0.12, -0.52, -0.84),
            l_foot_yaw=6.0, r_foot_yaw=-6.0,
        )

    def chase_l_passing(z_m: float) -> Dict[str, Any]:
        return make_sc_base(
            root_xz=(0.06, z_m),
            hips_ypr=(-2.0, 14.0, 4.0),
            chest_ypr=(2.0, 25.0, -4.0),
            head_ypr=(0.0, -4.0, 0.0),
            l_upper=(0.34, -0.90, 0.14),
            l_lower=(0.22, -0.68, 0.68),
            r_upper=(-0.30, -0.88, 0.34),
            r_lower=(-0.16, -0.22, 0.96),
            l_thigh=(0.12, -0.92, 0.34),
            l_shin=(0.10, -0.98, -0.14),
            r_thigh=(-0.16, -0.46, 0.87),
            r_shin=(-0.13, -0.72, -0.68),
            l_foot_yaw=5.0, r_foot_yaw=-6.0,
        )

    # Shared Supine Downed Pose for Knockdown end <-> GetUp start!
    supine_downed = make_sc_base(
        root_xz=(0.0, -1.05),
        hips_ypr=(4.0, -86.0, 2.0),
        chest_ypr=(2.0, -85.0, 0.0),
        head_ypr=(-6.0, -72.0, -6.0),
        r_upper=(-0.86, -0.06, 0.48),
        r_lower=(-0.78, -0.04, 0.62),
        r_pole=(0.0, 1.0, 0.1),
        l_upper=(0.86, -0.06, 0.48),
        l_lower=(0.74, -0.04, 0.66),
        l_pole=(0.0, 1.0, 0.1),
        l_thigh=(0.20, -0.08, 0.97),
        l_shin=(0.22, -0.18, 0.95),
        l_knee_pole=(0.12, 1.0, 0.0),
        r_thigh=(-0.22, -0.06, 0.97),
        r_shin=(-0.24, -0.20, 0.94),
        r_knee_pole=(-0.12, 1.0, 0.0),
        ground_all_body=True,
        target_min_y=0.10,
    )

    # Shared Stunned Slump Anchor (for seamless Stun_Loop!)
    stun_center = make_sc_base(
        root_xz=(0.0, 0.0),
        hips_ypr=(0.0, 16.0, 0.0),
        chest_ypr=(0.0, 32.0, 0.0),
        head_ypr=(0.0, 18.0, 8.0),
        # Both arms drawn up/inward clutching split skull & ribcage chasm!
        r_upper=(-0.38, -0.42, 0.82),
        r_lower=(0.35, 0.72, 0.60),
        l_upper=(0.38, -0.48, 0.78),
        l_lower=(-0.32, 0.64, 0.70),
        l_thigh=(0.18, -0.74, 0.64),
        l_shin=(0.16, -0.96, -0.20),
        r_thigh=(-0.18, -0.78, 0.58),
        r_shin=(-0.16, -0.97, -0.18),
        l_foot_yaw=14.0, r_foot_yaw=-14.0,
    )

    return [
        # ── 01 IDLE CLOSED (Solemn statue breathing + eerie head-listen tilt)
        {
            "key": "Idle_Closed",
            "name": "sc_mb_idle_closed",
            "title": "01 Idle_Closed (闭合石像待机 · 巍峨呼吸 + 诡异偏头倾听)",
            "context_pose": idle_closed,
            "stages": [
                {
                    "label": "listen_tilt_l",
                    "tokens": (8,),
                    **make_sc_base(
                        root_xz=(0.02, 0.0),
                        hips_ypr=(2.0, 1.5, 1.0),
                        chest_ypr=(4.0, 4.0, 1.5),
                        head_ypr=(14.0, -3.0, 18.0),  # Creepy sharp statue ear-cock!
                        r_upper=(-0.22, -0.96, 0.14),
                        r_lower=(-0.16, -0.91, 0.38),
                        l_upper=(0.24, -0.95, 0.16),
                        l_lower=(0.16, -0.90, 0.40),
                    ),
                },
                {
                    "label": "settle_exhale",
                    "tokens": (8,),
                    **make_sc_base(
                        root_xz=(0.0, 0.0),
                        hips_ypr=(0.0, 3.0, 0.0),
                        chest_ypr=(0.0, 7.0, 0.0),
                        head_ypr=(0.0, 4.0, 0.0),
                        r_upper=(-0.21, -0.97, 0.10),
                        r_lower=(-0.15, -0.93, 0.30),
                        l_upper=(0.21, -0.97, 0.10),
                        l_lower=(0.15, -0.93, 0.30),
                    ),
                },
                {
                    "label": "listen_tilt_r",
                    "tokens": (8,),
                    **make_sc_base(
                        root_xz=(-0.02, 0.0),
                        hips_ypr=(-2.0, 1.5, -1.0),
                        chest_ypr=(-4.0, 4.5, -1.5),
                        head_ypr=(-12.0, -2.0, -14.0),
                        r_upper=(-0.24, -0.95, 0.16),
                        r_lower=(-0.16, -0.90, 0.40),
                        l_upper=(0.22, -0.96, 0.14),
                        l_lower=(0.16, -0.91, 0.38),
                    ),
                },
                {"label": "close_loop", "tokens": (8,), **idle_closed},
            ],
        },
        # ── 02 IDLE OPEN (Predatory split-skull abyssal breathing)
        {
            "key": "Idle_Open",
            "name": "sc_mb_idle_open",
            "title": "02 Idle_Open (裂颅深渊待机 · 凶戾胸腔呼吸 + 捕食长爪)",
            "context_pose": idle_open,
            "stages": [
                {
                    "label": "abyss_inhale",
                    "tokens": (7,),
                    **make_sc_base(
                        root_xz=(0.03, 0.02),
                        hips_ypr=(4.0, 6.0, 1.5),
                        chest_ypr=(7.0, 10.0, 2.0),
                        head_ypr=(10.0, -6.0, 6.0),
                        r_upper=(-0.44, -0.84, 0.32),
                        r_lower=(-0.22, -0.68, 0.70),
                        l_upper=(0.44, -0.84, 0.32),
                        l_lower=(0.22, -0.68, 0.70),
                        l_thigh=(0.13, -0.94, 0.28), l_shin=(0.11, -0.99, 0.06),
                        r_thigh=(-0.14, -0.95, -0.22), r_shin=(-0.11, -0.98, -0.14),
                    ),
                },
                {
                    "label": "abyss_exhale_crouch",
                    "tokens": (7,),
                    **make_sc_base(
                        root_xz=(0.0, 0.0),
                        hips_ypr=(0.0, 11.0, 0.0),
                        chest_ypr=(0.0, 20.0, 0.0),
                        head_ypr=(0.0, 8.0, 0.0),
                        r_upper=(-0.34, -0.90, 0.22),
                        r_lower=(-0.18, -0.78, 0.60),
                        l_upper=(0.34, -0.90, 0.22),
                        l_lower=(0.18, -0.78, 0.60),
                        l_thigh=(0.14, -0.91, 0.36), l_shin=(0.12, -0.99, 0.02),
                        r_thigh=(-0.15, -0.92, -0.26), r_shin=(-0.12, -0.98, -0.16),
                    ),
                },
                {
                    "label": "abyss_scan_r",
                    "tokens": (7,),
                    **make_sc_base(
                        root_xz=(-0.03, -0.02),
                        hips_ypr=(-5.0, 7.0, -1.5),
                        chest_ypr=(-8.0, 12.0, -2.0),
                        head_ypr=(-12.0, -4.0, -6.0),
                        r_upper=(-0.42, -0.85, 0.30),
                        r_lower=(-0.22, -0.70, 0.68),
                        l_upper=(0.42, -0.85, 0.30),
                        l_lower=(0.22, -0.70, 0.68),
                        l_thigh=(0.13, -0.94, 0.28), l_shin=(0.11, -0.99, 0.06),
                        r_thigh=(-0.14, -0.95, -0.22), r_shin=(-0.11, -0.98, -0.14),
                    ),
                },
                {"label": "close_open", "tokens": (7,), **idle_open},
            ],
        },
        # ── 03 WALK (Tall looming oracle patrol: 4 half-steps, steady middle cycle)
        {
            "key": "Walk",
            "name": "sc_mb_walk",
            "title": "03 Walk (神谕石像潜步 · 挺拔沉稳巡游大步)",
            "context_pose": walk_r_contact(0.0),
            "stages": [
                {"label": "p1_Rpass", "tokens": (6,), **walk_r_passing(0.25)},
                {"label": "s1_Lcon",  "tokens": (6,), **walk_l_contact(0.50)},
                {"label": "p2_Lpass", "tokens": (6,), **walk_l_passing(0.75)},
                {"label": "s2_Rcon",  "tokens": (6,), **walk_r_contact(1.00)},
                {"label": "p3_Rpass", "tokens": (6,), **walk_r_passing(1.25)},
                {"label": "s3_Lcon",  "tokens": (6,), **walk_l_contact(1.50)},
                {"label": "p4_Lpass", "tokens": (6,), **walk_l_passing(1.75)},
                {"label": "s4_Rcon",  "tokens": (6,), **walk_r_contact(2.00)},
            ],
        },
        # ── 04 CHASE (Frenzied forward-leaning split-skull sprint)
        {
            "key": "Chase",
            "name": "sc_mb_chase",
            "title": "04 Chase (裂颅狂奔疾追 · 凶狠前倾高抬膝猛冲)",
            "context_pose": chase_r_contact(0.0),
            "stages": [
                {"label": "p1_Rpass", "tokens": (6,), **chase_r_passing(0.43)},
                {"label": "s1_Lcon",  "tokens": (6,), **chase_l_contact(0.86)},
                {"label": "p2_Lpass", "tokens": (6,), **chase_l_passing(1.29)},
                {"label": "s2_Rcon",  "tokens": (6,), **chase_r_contact(1.72)},
                {"label": "p3_Rpass", "tokens": (6,), **chase_r_passing(2.15)},
                {"label": "s3_Lcon",  "tokens": (6,), **chase_l_contact(2.58)},
                {"label": "p4_Lpass", "tokens": (6,), **chase_l_passing(3.01)},
                {"label": "s4_Rcon",  "tokens": (6,), **chase_r_contact(3.44)},
            ],
        },
        # ── 05 KNOCKDOWN (Heavy explosive knockback -> airborne tumble -> supine crash slam -> downed sprawl)
        {
            "key": "Knockdown",
            "name": "sc_mb_knockdown",
            "title": "05 Knockdown (击倒 · 重创轰飞仰翻重摔倒地)",
            "context_pose": idle_open,
            "stages": [
                {
                    "label": "blast_launch",
                    "tokens": (6,),
                    **make_sc_base(
                        root_xz=(0.0, -0.34),
                        hips_ypr=(-8.0, -34.0, -4.0),
                        chest_ypr=(-12.0, -46.0, -5.0),
                        head_ypr=(-6.0, -52.0, -6.0),
                        r_upper=(-0.82, 0.14, 0.56),
                        r_lower=(-0.66, 0.44, 0.60),
                        l_upper=(0.82, 0.18, 0.54),
                        l_lower=(0.64, 0.48, 0.58),
                        l_thigh=(0.18, -0.50, 0.84),
                        l_shin=(0.16, -0.84, 0.52),
                        r_thigh=(-0.20, -0.58, 0.78),
                        r_shin=(-0.18, -0.90, 0.38),
                        extra_y=0.14,  # Brief explosive off-balance lift!
                    ),
                },
                {
                    "label": "back_crash_impact",
                    "tokens": (6,),
                    "ground_all_body": True,
                    "target_min_y": 0.12,
                    **make_sc_base(
                        root_xz=(0.0, -0.82),
                        hips_ypr=(2.0, -78.0, 2.0),
                        chest_ypr=(0.0, -82.0, 0.0),
                        head_ypr=(-4.0, -66.0, -4.0),
                        r_upper=(-0.88, 0.10, 0.46),
                        r_lower=(-0.74, 0.32, 0.58),
                        r_pole=(0.0, 1.0, 0.1),
                        l_upper=(0.88, 0.12, 0.46),
                        l_lower=(0.72, 0.34, 0.60),
                        l_pole=(0.0, 1.0, 0.1),
                        l_thigh=(0.20, 0.18, 0.96),   # Legs kick upward briefly on impact rebound!
                        l_shin=(0.22, -0.24, 0.94),
                        l_knee_pole=(0.12, 1.0, 0.0),
                        r_thigh=(-0.22, 0.14, 0.96),
                        r_shin=(-0.24, -0.28, 0.92),
                        r_knee_pole=(-0.12, 1.0, 0.0),
                    ),
                },
                {"label": "supine_settle", "tokens": (6,), **supine_downed},
            ],
        },
        # ── 06 GETUP (Chained 1:1 from Knockdown final 4 frames -> plant hands/feet -> spider push-up -> stand!)
        {
            "key": "GetUp",
            "name": "sc_mb_getup",
            "title": "06 GetUp (击倒恢复 · 无缝接倒地末帧 → 撑地屈膝诡异爬起)",
            "chain_from": "Knockdown",
            "context_pose": supine_downed,
            "stages": [
                {
                    "label": "tuck_knees_prop_elbows",
                    "tokens": (6,),
                    "ground_all_body": True,
                    "target_min_y": 0.10,
                    **make_sc_base(
                        root_xz=(0.04, -0.96),
                        hips_ypr=(14.0, -56.0, 8.0),
                        chest_ypr=(18.0, -32.0, 10.0),
                        head_ypr=(10.0, 8.0, 6.0),
                        # Both arms reach back/down planting hands firmly onto stone floor!
                        r_upper=(-0.56, -0.66, -0.50),
                        r_lower=(-0.30, -0.90, -0.32),
                        r_pole=(0.2, 0.1, -1.0),
                        l_upper=(0.54, -0.68, -0.48),
                        l_lower=(0.28, -0.91, -0.30),
                        l_pole=(-0.2, 0.1, -1.0),
                        # Knees draw up tightly so feet plant under hips
                        l_thigh=(0.24, 0.42, 0.87),
                        l_shin=(0.20, -0.90, 0.38),
                        l_knee_pole=(0.15, 1.0, 0.0),
                        r_thigh=(-0.22, 0.36, 0.90),
                        r_shin=(-0.18, -0.92, 0.34),
                        r_knee_pole=(-0.15, 1.0, 0.0),
                    ),
                },
                {
                    "label": "hand_plant_crouch_lift",
                    "tokens": (7,),
                    **make_sc_base(
                        root_xz=(0.02, -0.68),
                        hips_ypr=(6.0, 32.0, 4.0),
                        chest_ypr=(8.0, 46.0, 4.0),
                        head_ypr=(0.0, 8.0, 0.0),
                        # Hands pushing down off stone near knees as hips surge upward!
                        r_upper=(-0.38, -0.84, 0.38),
                        r_lower=(-0.24, -0.94, 0.24),
                        l_upper=(0.38, -0.84, 0.38),
                        l_lower=(0.24, -0.94, 0.24),
                        # Deep athletic crouch transferring full weight onto both planted feet!
                        l_thigh=(0.18, -0.34, 0.92),
                        l_shin=(0.16, -0.86, -0.48),
                        r_thigh=(-0.18, -0.42, 0.88),
                        r_shin=(-0.16, -0.90, -0.40),
                    ),
                },
                {
                    "label": "uncurl_surge_up",
                    "tokens": (6,),
                    **make_sc_base(
                        root_xz=(0.0, -0.56),
                        hips_ypr=(0.0, 14.0, 0.0),
                        chest_ypr=(0.0, 22.0, 0.0),
                        head_ypr=(0.0, -8.0, 0.0),
                        r_upper=(-0.48, -0.80, 0.36),
                        r_lower=(-0.26, -0.66, 0.70),
                        l_upper=(0.48, -0.80, 0.36),
                        l_lower=(0.26, -0.66, 0.70),
                        l_thigh=(0.14, -0.84, 0.52),
                        l_shin=(0.12, -0.98, -0.10),
                        r_thigh=(-0.14, -0.88, -0.38),
                        r_shin=(-0.12, -0.98, -0.14),
                    ),
                },
                {"label": "stand_ready", "tokens": (6,), **make_sc_base(root_xz=(0.0, -0.52), **{k: v for k, v in idle_open.items() if k != "root_xz"})},
            ],
        },
        # ── 07 HIT REACT (Short sharp 0.65s chest/head impact recoil -> athletic snap recovery!)
        {
            "key": "HitReact",
            "name": "sc_mb_hitreact",
            "title": "07 HitReact (受击 · 0.65s 短促胸头重创后仰拧肩反馈)",
            "context_pose": idle_open,
            "stages": [
                {
                    "label": "sharp_impact",
                    "tokens": (6,),
                    **make_sc_base(
                        root_xz=(-0.05, -0.18),
                        hips_ypr=(-14.0, -10.0, -5.0),
                        chest_ypr=(-24.0, -20.0, -8.0),
                        head_ypr=(-16.0, -32.0, -10.0),
                        r_upper=(-0.74, -0.44, 0.50),
                        r_lower=(-0.54, -0.28, 0.78),
                        l_upper=(0.68, -0.32, 0.66),
                        l_lower=(0.40, 0.14, 0.90),
                        l_thigh=(0.15, -0.86, 0.48), l_shin=(0.12, -0.97, 0.18),
                        r_thigh=(-0.20, -0.88, -0.42), r_shin=(-0.16, -0.95, -0.26),
                    ),
                },
                {"label": "snap_recover", "tokens": (6,), **idle_open},
            ],
        },
        # ── 08 STUN LOOP (Continuous posture-broken / resonance-shattered dizzy stagger loop!)
        {
            "key": "Stun_Loop",
            "name": "sc_mb_stun_loop",
            "title": "08 Stun_Loop (眩晕循环 · 破韧/破碑反噬佝偻抱头 8 字晕晃)",
            "context_pose": stun_center,
            "stages": [
                {
                    "label": "vertigo_left",
                    "tokens": (7,),
                    **make_sc_base(
                        root_xz=(0.10, 0.04),
                        hips_ypr=(12.0, 20.0, 9.0),
                        chest_ypr=(18.0, 38.0, 12.0),
                        head_ypr=(16.0, 22.0, 24.0),
                        # Left hand claws head split, right hand clutches ribcage chasm
                        l_upper=(0.42, -0.24, 0.86),
                        l_lower=(-0.26, 0.84, 0.48),
                        r_upper=(-0.36, -0.58, 0.72),
                        r_lower=(0.48, 0.46, 0.74),
                        l_thigh=(0.20, -0.70, 0.68), l_shin=(0.18, -0.95, -0.22),
                        r_thigh=(-0.18, -0.80, 0.54), r_shin=(-0.16, -0.97, -0.16),
                        l_foot_yaw=16.0, r_foot_yaw=-14.0,
                    ),
                },
                {
                    "label": "buckle_deep",
                    "tokens": (6,),
                    **make_sc_base(
                        root_xz=(0.0, -0.04),
                        hips_ypr=(0.0, 24.0, 0.0),
                        chest_ypr=(0.0, 44.0, 0.0),
                        head_ypr=(0.0, 30.0, -6.0),
                        r_upper=(-0.34, -0.44, 0.82),
                        r_lower=(0.42, 0.68, 0.60),
                        l_upper=(0.34, -0.44, 0.82),
                        l_lower=(-0.42, 0.68, 0.60),
                        l_thigh=(0.20, -0.66, 0.72), l_shin=(0.18, -0.94, -0.28),
                        r_thigh=(-0.20, -0.66, 0.72), r_shin=(-0.18, -0.94, -0.28),
                        l_foot_yaw=14.0, r_foot_yaw=-14.0,
                    ),
                },
                {
                    "label": "vertigo_right",
                    "tokens": (7,),
                    **make_sc_base(
                        root_xz=(-0.10, 0.04),
                        hips_ypr=(-12.0, 20.0, -9.0),
                        chest_ypr=(-18.0, 38.0, -12.0),
                        head_ypr=(-16.0, 22.0, -24.0),
                        r_upper=(-0.42, -0.24, 0.86),
                        r_lower=(0.26, 0.84, 0.48),
                        l_upper=(0.36, -0.58, 0.72),
                        l_lower=(-0.48, 0.46, 0.74),
                        l_thigh=(0.18, -0.80, 0.54), l_shin=(0.16, -0.97, -0.16),
                        r_thigh=(-0.20, -0.70, 0.68), r_shin=(-0.18, -0.95, -0.22),
                        l_foot_yaw=14.0, r_foot_yaw=-16.0,
                    ),
                },
                {"label": "return_stun", "tokens": (6,), **stun_center},
            ],
        },
        # ── 09 DEATH (Colossal statue power-loss knee buckle -> heavy sideways-back collapse -> dead rest!)
        {
            "key": "Death",
            "name": "sc_mb_death",
            "title": "09 Death (死亡 · 巨像膝软失力 → 侧仰崩塌砸地 → 60% 交接布娃娃)",
            "context_pose": idle_open,
            "stages": [
                {
                    "label": "knee_buckle_collapse",
                    "tokens": (6,),
                    **make_sc_base(
                        root_xz=(0.04, -0.16),
                        hips_ypr=(-14.0, 26.0, -10.0),
                        chest_ypr=(-20.0, 38.0, -14.0),
                        head_ypr=(-10.0, -18.0, -18.0),
                        r_upper=(-0.56, -0.72, 0.40),
                        r_lower=(-0.42, -0.84, 0.34),
                        l_upper=(0.52, -0.76, 0.38),
                        l_lower=(0.36, -0.86, 0.36),
                        l_thigh=(0.18, -0.44, 0.88), l_shin=(0.16, -0.78, -0.60),
                        r_thigh=(-0.20, -0.48, 0.85), r_shin=(-0.18, -0.82, -0.54),
                    ),
                },
                {
                    "label": "side_back_topple",
                    "tokens": (7,),
                    "ground_all_body": True,
                    "target_min_y": 0.14,
                    **make_sc_base(
                        root_xz=(-0.24, -0.66),
                        hips_ypr=(-24.0, -64.0, -16.0),
                        chest_ypr=(-28.0, -70.0, -14.0),
                        head_ypr=(-18.0, -64.0, -12.0),
                        r_upper=(-0.86, -0.18, 0.46),
                        r_lower=(-0.84, -0.14, 0.52),
                        r_pole=(0.0, 1.0, 0.1),
                        l_upper=(0.82, -0.12, 0.54),
                        l_lower=(0.76, -0.06, 0.64),
                        l_pole=(0.0, 1.0, 0.1),
                        l_thigh=(0.24, -0.32, 0.91), l_shin=(0.26, -0.58, 0.76),
                        l_knee_pole=(0.15, 1.0, 0.0),
                        r_thigh=(-0.26, -0.36, 0.89), r_shin=(-0.28, -0.64, 0.70),
                        r_knee_pole=(-0.15, 1.0, 0.0),
                    ),
                },
                {
                    "label": "dead_floor_sprawl",
                    "tokens": (7,),
                    "ground_all_body": True,
                    "target_min_y": 0.10,
                    **make_sc_base(
                        root_xz=(-0.34, -1.04),
                        hips_ypr=(-28.0, -87.0, -10.0),
                        chest_ypr=(-26.0, -88.0, -8.0),
                        head_ypr=(-16.0, -82.0, -18.0),
                        r_upper=(-0.92, -0.05, 0.38),
                        r_lower=(-0.95, -0.04, 0.30),
                        r_pole=(0.0, 1.0, 0.1),
                        l_upper=(0.88, -0.05, 0.46),
                        l_lower=(0.92, -0.04, 0.38),
                        l_pole=(0.0, 1.0, 0.1),
                        l_thigh=(0.20, -0.08, 0.97), l_shin=(0.28, -0.18, 0.94),
                        l_knee_pole=(0.15, 1.0, 0.0),
                        r_thigh=(-0.24, -0.10, 0.96), r_shin=(-0.20, -0.22, 0.95),
                        r_knee_pole=(-0.15, 1.0, 0.0),
                    ),
                },
            ],
        },
    ]


def render_skeleton_sheet(records: List[Dict[str, Any]], out_dir: Path) -> Path:
    EDGES = [
        (0, 3), (3, 6), (6, 9), (9, 12), (12, 15),
        (0, 1), (1, 4), (4, 7), (7, 10),
        (0, 2), (2, 5), (5, 8), (8, 11),
        (9, 13), (13, 16), (16, 18), (18, 20),
        (9, 14), (14, 17), (17, 19), (19, 21),
    ]
    R_JOINTS = {2, 5, 8, 11, 14, 17, 19, 21}
    L_JOINTS = {1, 4, 7, 10, 13, 16, 18, 20}

    def project(pts3, w, h, cx_ref, cz_ref, az_deg):
        az = math.radians(az_deg)
        el = math.radians(14.0)
        ca, sa = math.cos(az), math.sin(az)
        ce, se = math.cos(el), math.sin(el)
        x = pts3[:, 0] - cx_ref
        y = pts3[:, 1] - 0.80
        z = pts3[:, 2] - cz_ref
        xr = x * ca + z * sa
        zr = -x * sa + z * ca
        yr = y * ce - zr * se
        scale = min(w, h) * 0.40
        return np.stack([w * 0.5 + xr * scale, h * 0.56 - yr * scale], axis=-1)

    try:
        font_b = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 16)
        font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 13)
    except Exception:
        font_b = font_s = ImageFont.load_default()

    tw, th = 240, 210
    ncols = 6
    nrows = len(records)
    sheet = Image.new("RGB", (ncols * tw + 12, nrows * (th + 24) + 38), (14, 17, 22))
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 8), "NVIDIA MotionBricks FP16 - SK_SteleCantor 9-Clip Basic Suite (Orange=Right, Blue=Left, Green=FootContact)", fill=(235, 244, 252), font=font_b)

    for r_idx, rec in enumerate(records):
        j3 = rec["joints3d"]
        fc = rec["foot_contacts"]
        T = len(j3)
        fps = rec["fps"]
        y_hdr = 34 + r_idx * (th + 24)
        draw.text((8, y_hdr + 2), f"{rec['title']}  ({T}f / {(T-1)/fps:.2f}s · {sum(rec['gen_ms']):.1f}ms TRT)", fill=(120, 215, 255), font=font_s)
        y_row = y_hdr + 20
        az_deg = 62.0 if rec["key"] in ("Walk", "Chase", "Knockdown", "GetUp", "Death") else 24.0
        fracs = (0.35, 0.48, 0.60, 0.72, 0.85, 0.98) if rec["key"] in ("Walk", "Chase") else (0.0, 0.20, 0.40, 0.60, 0.80, 0.98)
        for c_idx, fr in enumerate(fracs):
            fi = min(T - 1, int(round(fr * (T - 1))))
            x0, y0 = 6 + c_idx * tw, y_row
            draw.rectangle((x0, y0, x0 + tw - 1, y0 + th - 1), fill=(20, 24, 30), outline=(44, 52, 62))
            p2 = project(j3[fi], tw, th, float(j3[fi, 0, 0]), float(j3[fi, 0, 2]), az_deg)
            for a, b in EDGES:
                col = (245, 152, 66) if (b in R_JOINTS) else ((96, 185, 255) if (b in L_JOINTS) else (235, 240, 246))
                draw.line((x0 + p2[a, 0], y0 + p2[a, 1], x0 + p2[b, 0], y0 + p2[b, 1]), fill=col, width=3)
            for ci, ji in enumerate((7, 10, 8, 11)):
                if fc is not None and fc[fi, ci] > 0.5:
                    px, py = x0 + p2[ji, 0], y0 + p2[ji, 1]
                    draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=(72, 235, 128))
            draw.text((x0 + 6, y0 + 4), f"{fi/fps:.2f}s (f{fi})", fill=(210, 224, 236), font=font_s)

    sheet_path = out_dir / "PREVIEW_sc_mb_basic9_skeleton_sheet.png"
    sheet.save(str(sheet_path))
    return sheet_path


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

    specs = get_basic_suite_specs()
    records = []
    prov_items = []
    saved_end_ctx: Dict[str, np.ndarray] = {}

    with MotionBricksSOMAEngine(SOMA_N1_FP16_ONNX_PATH, build_options=opts) as engine, wp.ScopedStream(engine.stream):
        context = engine.create_input(skel)
        target = engine.create_input(skel)
        output = engine.create_output(skel)

        for spec in specs:
            all_poses: List[np.ndarray] = []
            all_fc: List[np.ndarray] = []
            gen_ms: List[float] = []
            stage_info: List[Dict[str, Any]] = []

            if "chain_from" in spec and spec["chain_from"] in saved_end_ctx:
                ctx_np = saved_end_ctx[spec["chain_from"]].copy()
            else:
                base_p = build_pose_grounded(builder, spec["context_pose"])
                ctx_np = np.repeat(base_p[None, :, :], MODEL_POSES_PER_TOKEN, axis=0)

            for s_idx, stage in enumerate(spec["stages"]):
                tgt_np = build_pose_grounded(builder, stage)[None, :, :]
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
                stage_info.append({"label": stage["label"], "frames": int(len(seg_poses)), "ms": round(dt_ms, 2)})
                ctx_np = output.poses[n_f - MODEL_POSES_PER_TOKEN : n_f].numpy().copy()

            saved_end_ctx[spec["key"]] = ctx_np.copy()

            merged_poses = np.concatenate(all_poses, axis=0)
            merged_fc = np.concatenate(all_fc, axis=0)
            poses_52, trans, joints3d_22, rt_err = mb.soma_local_poses_to_smplh22(merged_poses, skel)
            assert rt_err < 1e-4, f"Roundtrip error {rt_err} too high!"

            out_npz = OUT_CAND_DIR / f"{spec['name']}.npz"
            out_bvh = OUT_CAND_DIR / f"{spec['name']}.bvh"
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

            prov_items.append({
                "key": spec["key"],
                "name": spec["name"],
                "title": spec["title"],
                "npz_path": str(out_npz),
                "bvh_path": str(out_bvh),
                "total_gen_ms": round(sum(gen_ms), 2),
                "stages": stage_info,
                "roundtrip_max_err": float(f"{rt_err:.3e}"),
                **metrics,
            })
            records.append({
                "key": spec["key"],
                "name": spec["name"],
                "title": spec["title"],
                "joints3d": joints3d_22,
                "foot_contacts": merged_fc,
                "fps": float(MODEL_SAMPLE_RATE),
                "gen_ms": gen_ms,
            })
            print(f"[MotionBricks OK] {spec['key']:12s}: {metrics['frames']:3d}f ({metrics['duration_sec']:.2f}s), "
                  f"TRT={sum(gen_ms):5.1f}ms, disp={metrics['root_displacement_m']:.2f}m, slide={metrics['foot_slide_cm_s']:.1f}cm/s, rt={rt_err:.2e}", flush=True)

    sheet_path = render_skeleton_sheet(records, OUT_REV_DIR)
    prov = {
        "monster": "SteleCantor",
        "suite": "MotionBricks_BasicSuite_20261224",
        "engine": "NVIDIA MotionBricks v0.2.0 (MotionBricks-SOMA-RP-v1 FP16 TensorRT)",
        "commercial_clean": True,
        "eval_bvh_used": [],
        "preview_sheet": str(sheet_path),
        "clips": prov_items,
    }
    (OUT_SRC_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_REV_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[DONE] 9-Clip Basic Skeleton Sheet: {sheet_path}", flush=True)


if __name__ == "__main__":
    main()
