"""Step 9: Reconstruct the ENTIRE ChainWatcher 5-State Animation Machine (Idle, Walk, Chase, Hit, Death)
using Local NVIDIA MotionBricks v0.2.0 (`MotionBricks-SOMA-RP-v1` FP16 TensorRT on RTX 3080 Ti).

Commercial License Guarantee:
  - 100% NVIDIA MotionBricks SOMA model (NVIDIA Open Model Agreement, commercial OK).
  - ZERO NVIDIA evaluation-only demo BVH files are loaded!
  - All starting context poses and stage targets are analytically constructed in SOMA Y-up (+Z fwd, +X left)
    world space around ONE unified heavy hunched 290cm lantern-giant canonical anchor (`IDLE_BASE`),
    so Idle <-> Walk <-> Chase <-> AttackLanternWhip <-> Hit <-> Death share 100% cohesive posture & silhouette!

Outputs (WORKFLOW.md §4.1):
  - Raw .npz / .bvh / provenance.json:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/MotionBricks_FullSuite_20261216/
  - 5-State Skeleton Contact Sheet & Multi-Panel GIF:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/MotionBricks_FullSuite_20261216/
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

OUT_SRC_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\MotionBricks_FullSuite_20261216")
OUT_CAND_DIR = OUT_SRC_DIR / "Candidates"
OUT_REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\MotionBricks_FullSuite_20261216")


# ==============================================================================
# Extended Grounding Helper (supports supine Death poses where Back/Hips touch floor!)
# ==============================================================================
def build_pose_grounded(builder: s6.SOMAPoseBuilder, spec: Dict[str, Any]) -> np.ndarray:
    """Build world-space SOMA-77 pose with optional whole-body floor grounding for supine falls."""
    pose = s6.build_world_combat_pose(builder, spec)
    if not spec.get("ground_all_body", False):
        return pose

    # Compute exact FK world Y of all key body joints so supine collapse rests cleanly ON floor Y=0.10m!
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
    body_names = ("Hips", "Spine1", "Spine2", "Chest", "Head", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot")
    idxs = [builder.name_to_idx[n] for n in body_names if n in builder.name_to_idx]
    min_y = float(min(P_w[i, 1] for i in idxs))
    target_min_y = float(spec.get("target_min_y", 0.11))
    pose[0, 1] = np.float32(float(pose[0, 1]) + (target_min_y - min_y))
    return pose


# ==============================================================================
# Canonical Heavy Hunched 290cm Lantern-Giant Anchor Pose (`IDLE_BASE`)
# ==============================================================================
def make_idle_base(
    root_xz: Tuple[float, float] = (0.0, 0.0),
    hips_ypr: Tuple[float, float, float] = (0.0, 14.0, 0.0),
    chest_ypr: Tuple[float, float, float] = (0.0, 26.0, 0.0),
    head_ypr: Tuple[float, float, float] = (0.0, 4.0, 0.0),
    r_upper=(-0.44, -0.88, 0.16),
    r_lower=(-0.30, -0.92, 0.28),
    l_upper=(0.36, -0.86, 0.34),
    l_lower=(0.16, -0.76, 0.62),
    l_thigh=(0.16, -0.86, 0.48),
    l_shin=(0.14, -0.98, 0.14),
    r_thigh=(-0.22, -0.88, -0.42),
    r_shin=(-0.18, -0.96, -0.22),
    l_foot_yaw: float = 10.0,
    r_foot_yaw: float = -14.0,
    **extra,
) -> Dict[str, Any]:
    d: Dict[str, Any] = {
        "root_xz": root_xz,
        "hips_ypr": hips_ypr,
        "chest_ypr": chest_ypr,
        "head_ypr": head_ypr,
        "r_upper": r_upper,
        "r_lower": r_lower,
        "r_pole": (0.25, 0.10, 1.0),
        "l_upper": l_upper,
        "l_lower": l_lower,
        "l_pole": (-0.25, 0.10, 1.0),
        "l_thigh": l_thigh,
        "l_shin": l_shin,
        "r_thigh": r_thigh,
        "r_shin": r_shin,
        "l_foot_yaw": l_foot_yaw,
        "r_foot_yaw": r_foot_yaw,
    }
    d.update(extra)
    return d


# ==============================================================================
# Full 5-State MotionBricks Choreographies (100% Pure SOMA FP16!)
# ==============================================================================
def get_full_suite_specs() -> List[Dict[str, Any]]:
    idle_base = make_idle_base()

    # ── 02 WALK: Tall Looming Heavy Sentinel Patrol (upright +16 deg hunch, slow deliberate steps, relaxed arms)
    def walk_left_contact(z_m: float) -> Dict[str, Any]:
        return make_idle_base(
            root_xz=(0.04, z_m),
            hips_ypr=(-7.0, 6.0, 2.5),
            chest_ypr=(6.0, 15.0, -2.5),
            head_ypr=(9.0, 0.0, 0.0),       # Calm predatory territory scan while patrolling!
            # Relaxed heavy downward lantern carry with gentle forward stride sway
            r_upper=(-0.40, -0.90, 0.18),
            r_lower=(-0.30, -0.94, 0.22),
            # Relaxed low-hanging left broken-chain arm
            l_upper=(0.28, -0.94, -0.20),
            l_lower=(0.22, -0.96, -0.14),
            # Measured heavy patrol step (shorter, taller stance!)
            l_thigh=(0.12, -0.88, 0.45),
            l_shin=(0.10, -0.96, 0.24),
            r_thigh=(-0.15, -0.90, -0.40),
            r_shin=(-0.13, -0.88, -0.44),
            l_foot_yaw=6.0,
            r_foot_yaw=-6.0,
        )

    def walk_left_passing(z_m: float) -> Dict[str, Any]:
        return make_idle_base(
            root_xz=(0.06, z_m),
            hips_ypr=(0.0, 5.0, 3.0),
            chest_ypr=(0.0, 14.0, -3.0),
            head_ypr=(4.0, 0.0, 0.0),
            r_upper=(-0.42, -0.90, 0.04),
            r_lower=(-0.32, -0.94, 0.12),
            l_upper=(0.28, -0.96, 0.04),
            l_lower=(0.20, -0.95, 0.22),
            l_thigh=(0.10, -0.99, 0.06),
            l_shin=(0.08, -0.99, -0.05),
            r_thigh=(-0.16, -0.84, 0.50),
            r_shin=(-0.14, -0.92, -0.36),
            l_foot_yaw=5.0,
            r_foot_yaw=-6.0,
        )

    def walk_right_contact(z_m: float) -> Dict[str, Any]:
        return make_idle_base(
            root_xz=(-0.04, z_m),
            hips_ypr=(7.0, 6.0, -2.5),
            chest_ypr=(-6.0, 15.0, 2.5),
            head_ypr=(-9.0, 0.0, 0.0),
            r_upper=(-0.42, -0.90, -0.14),
            r_lower=(-0.32, -0.95, -0.06),
            l_upper=(0.26, -0.92, 0.28),
            l_lower=(0.16, -0.86, 0.48),
            r_thigh=(-0.14, -0.88, 0.45),
            r_shin=(-0.12, -0.96, 0.24),
            l_thigh=(0.14, -0.90, -0.40),
            l_shin=(0.12, -0.88, -0.44),
            l_foot_yaw=6.0,
            r_foot_yaw=-6.0,
        )

    def walk_right_passing(z_m: float) -> Dict[str, Any]:
        return make_idle_base(
            root_xz=(-0.06, z_m),
            hips_ypr=(0.0, 5.0, -3.0),
            chest_ypr=(0.0, 14.0, 3.0),
            head_ypr=(-4.0, 0.0, 0.0),
            r_upper=(-0.42, -0.90, 0.04),
            r_lower=(-0.32, -0.94, 0.12),
            l_upper=(0.28, -0.96, 0.04),
            l_lower=(0.20, -0.95, 0.22),
            r_thigh=(-0.12, -0.99, 0.06),
            r_shin=(-0.10, -0.99, -0.05),
            l_thigh=(0.15, -0.84, 0.50),
            l_shin=(0.13, -0.92, -0.36),
            l_foot_yaw=6.0,
            r_foot_yaw=-5.0,
        )

    # ── 03 CHASE: Natural Heavyweight Titan Predator Sprint (28 deg athletic forward lean, true anatomical bent-elbow sprint drive!)
    def chase_left_contact(z_m: float) -> Dict[str, Any]:
        return make_idle_base(
            root_xz=(0.05, z_m),
            hips_ypr=(-11.0, 14.0, 3.0),
            chest_ypr=(10.0, 28.0, -3.0),   # Natural athletic charging lean (distinct from Walk 15 deg, ZERO broken-back 64 deg!)
            head_ypr=(0.0, 6.0, 0.0),       # Predatory giant eyeball locked straight on target!
            # Right arm naturally hauls the 170 kg 6-lantern bundle forward alongside right flank (zero chicken-wing!)
            r_upper=(-0.36, -0.86, 0.36),
            r_lower=(-0.26, -0.82, 0.51),
            # Left arm swings naturally back with anatomical forward-bent elbow (ZERO backwards elbow flip!)
            l_upper=(0.22, -0.84, -0.49),
            l_lower=(0.14, -0.96, 0.24),
            # Powerful natural giant charging stride!
            l_thigh=(0.16, -0.62, 0.77),
            l_shin=(0.12, -0.92, 0.37),
            r_thigh=(-0.18, -0.70, -0.69),
            r_shin=(-0.14, -0.56, -0.82),
            l_foot_yaw=6.0,
            r_foot_yaw=-6.0,
        )

    def chase_left_passing(z_m: float) -> Dict[str, Any]:
        return make_idle_base(
            root_xz=(0.06, z_m),
            hips_ypr=(-2.0, 13.0, 4.0),
            chest_ypr=(2.0, 27.0, -4.0),
            head_ypr=(0.0, 5.0, 0.0),
            r_upper=(-0.38, -0.92, 0.08),
            r_lower=(-0.28, -0.90, 0.34),
            l_upper=(0.24, -0.95, -0.18),
            l_lower=(0.12, -0.68, 0.72),
            l_thigh=(0.14, -0.92, 0.36),
            l_shin=(0.12, -0.98, -0.14),
            r_thigh=(-0.20, -0.50, 0.84),   # Clean powerful charging knee drive!
            r_shin=(-0.16, -0.74, -0.65),
            l_foot_yaw=5.0,
            r_foot_yaw=-6.0,
        )

    def chase_right_contact(z_m: float) -> Dict[str, Any]:
        return make_idle_base(
            root_xz=(-0.05, z_m),
            hips_ypr=(11.0, 14.0, -3.0),
            chest_ypr=(-10.0, 28.0, 3.0),
            head_ypr=(0.0, 6.0, 0.0),
            # Right arm swings naturally back along right flank carrying heavy lanterns (anatomical slight forward forearm bend)
            r_upper=(-0.38, -0.88, -0.28),
            r_lower=(-0.28, -0.95, 0.14),
            # Left arm pumps powerfully forward-upward with crisp 90-deg athletic runner's elbow bend (NO stiff zombie arm!)
            l_upper=(0.20, -0.78, 0.59),
            l_lower=(0.04, 0.42, 0.91),
            r_thigh=(-0.16, -0.62, 0.77),
            r_shin=(-0.12, -0.92, 0.37),
            l_thigh=(0.18, -0.70, -0.69),
            l_shin=(0.14, -0.56, -0.82),
            l_foot_yaw=6.0,
            r_foot_yaw=-6.0,
        )

    def chase_right_passing(z_m: float) -> Dict[str, Any]:
        return make_idle_base(
            root_xz=(-0.06, z_m),
            hips_ypr=(2.0, 13.0, -4.0),
            chest_ypr=(-2.0, 27.0, 4.0),
            head_ypr=(0.0, 5.0, 0.0),
            r_upper=(-0.38, -0.92, 0.04),
            r_lower=(-0.28, -0.92, 0.28),
            l_upper=(0.24, -0.92, 0.30),
            l_lower=(0.10, -0.28, 0.95),
            r_thigh=(-0.14, -0.92, 0.36),
            r_shin=(-0.12, -0.98, -0.14),
            l_thigh=(0.20, -0.50, 0.84),
            l_shin=(0.16, -0.74, -0.65),
            l_foot_yaw=6.0,
            r_foot_yaw=-5.0,
        )

    return [
        # ── 01 IDLE (3.6s seamless breathing & predatory eyeball scan) ───────
        {
            "key": "Idle",
            "name": "cw_mb_idle",
            "title": "01 Idle (MotionBricks FP16 · 沉重喘息重心微摆 + 眼球左右巡视)",
            "context_pose": idle_base,
            "stages": [
                {
                    "label": "inhale_left",
                    "tokens": (9,),
                    **make_idle_base(
                        root_xz=(0.04, 0.02),
                        hips_ypr=(5.0, 12.0, 2.0),
                        chest_ypr=(8.0, 20.0, 2.0),
                        head_ypr=(16.0, 2.0, 3.0),
                        r_upper=(-0.46, -0.87, 0.18),
                        r_lower=(-0.32, -0.91, 0.28),
                        l_upper=(0.38, -0.84, 0.38),
                        l_lower=(0.18, -0.72, 0.66),
                    ),
                },
                {
                    "label": "exhale_hunch",
                    "tokens": (9,),
                    **make_idle_base(
                        root_xz=(0.0, 0.0),
                        hips_ypr=(0.0, 17.0, 0.0),
                        chest_ypr=(0.0, 31.0, 0.0),
                        head_ypr=(0.0, 7.0, 0.0),
                        r_upper=(-0.42, -0.90, 0.14),
                        r_lower=(-0.28, -0.93, 0.24),
                        l_upper=(0.34, -0.88, 0.32),
                        l_lower=(0.16, -0.80, 0.58),
                    ),
                },
                {
                    "label": "inhale_right",
                    "tokens": (9,),
                    **make_idle_base(
                        root_xz=(-0.04, -0.02),
                        hips_ypr=(-6.0, 12.0, -2.0),
                        chest_ypr=(-9.0, 21.0, -2.0),
                        head_ypr=(-16.0, 3.0, -3.0),
                        r_upper=(-0.48, -0.86, 0.12),
                        r_lower=(-0.34, -0.90, 0.24),
                        l_upper=(0.36, -0.82, 0.44),
                        l_lower=(0.16, -0.68, 0.72),
                    ),
                },
                {"label": "close_idle", "tokens": (9,), **idle_base},
            ],
        },
        # ── 02 WALK (Tall looming slow patrol: 0.48m half-steps, steady calm cadence!)
        {
            "key": "Walk",
            "name": "cw_mb_walk",
            "title": "02 Walk (MotionBricks FP16 · 挺身沉重巡逻慢步 · 1.60s 稳态循环)",
            "context_pose": walk_right_contact(0.0),
            "stages": [
                {"label": "p1_Rpass", "tokens": (6,), **walk_right_passing(0.24)},
                {"label": "s1_Lcon",  "tokens": (6,), **walk_left_contact(0.48)},
                {"label": "p2_Lpass", "tokens": (6,), **walk_left_passing(0.72)},
                {"label": "s2_Rcon",  "tokens": (6,), **walk_right_contact(0.96)},
                {"label": "p3_Rpass", "tokens": (6,), **walk_right_passing(1.20)},
                {"label": "s3_Lcon",  "tokens": (6,), **walk_left_contact(1.44)},
                {"label": "p4_Lpass", "tokens": (6,), **walk_left_passing(1.68)},
                {"label": "s4_Rcon",  "tokens": (6,), **walk_right_contact(1.92)},
            ],
        },
        # ── 03 CHASE (Natural heavyweight titan sprint: 0.86m half-steps, powerful athletic stride!)
        {
            "key": "Chase",
            "name": "cw_mb_chase",
            "title": "03 Chase (MotionBricks FP16 · 自然重步前倾猛冲 · 1.05s 巨汉疾步)",
            "context_pose": chase_right_contact(0.0),
            "stages": [
                {"label": "p1_Rpass", "tokens": (6,), **chase_right_passing(0.43)},
                {"label": "s1_Lcon",  "tokens": (6,), **chase_left_contact(0.86)},
                {"label": "p2_Lpass", "tokens": (6,), **chase_left_passing(1.29)},
                {"label": "s2_Rcon",  "tokens": (6,), **chase_right_contact(1.72)},
                {"label": "p3_Rpass", "tokens": (6,), **chase_right_passing(2.15)},
                {"label": "s3_Lcon",  "tokens": (6,), **chase_left_contact(2.58)},
                {"label": "p4_Lpass", "tokens": (6,), **chase_left_passing(3.01)},
                {"label": "s4_Rcon",  "tokens": (6,), **chase_right_contact(3.44)},
            ],
        },
        # ── 04 HIT (Instant chest/eyeball recoil + outward heavy lantern brace)
        {
            "key": "Hit",
            "name": "cw_mb_hit",
            "title": "04 Hit (MotionBricks FP16 · 胸头重创后仰踉跄 + 提灯外撑避腿)",
            "context_pose": idle_base,
            "stages": [
                {
                    "label": "impact_recoil",
                    "tokens": (6,),
                    **make_idle_base(
                        root_xz=(-0.06, -0.26),
                        hips_ypr=(-16.0, -8.0, -5.0),
                        chest_ypr=(-26.0, -16.0, -7.0),
                        head_ypr=(-16.0, -28.0, -8.0),
                        # Brace heavy lantern arm cleanly outward-right (zero leg/floor clip!)
                        r_upper=(-0.74, -0.60, 0.30),
                        r_lower=(-0.64, -0.70, 0.32),
                        # Left arm flings upward-outward reflexively
                        l_upper=(0.66, -0.18, 0.72),
                        l_lower=(0.38, 0.24, 0.89),
                        # Left foot anchored front, right foot staggers back!
                        l_thigh=(0.18, -0.80, 0.56),
                        l_shin=(0.14, -0.96, 0.24),
                        r_thigh=(-0.26, -0.82, -0.50),
                        r_shin=(-0.20, -0.92, -0.34),
                    ),
                },
                {
                    "label": "stagger_catch",
                    "tokens": (6,),
                    **make_idle_base(
                        root_xz=(-0.04, -0.18),
                        hips_ypr=(-8.0, 22.0, -2.0),
                        chest_ypr=(-12.0, 36.0, -2.0),
                        head_ypr=(-4.0, 10.0, -2.0),
                        r_upper=(-0.56, -0.80, 0.22),
                        r_lower=(-0.44, -0.86, 0.26),
                        l_upper=(0.44, -0.72, 0.54),
                        l_lower=(0.18, -0.58, 0.79),
                        l_thigh=(0.18, -0.76, 0.62),
                        l_shin=(0.14, -0.97, 0.18),
                        r_thigh=(-0.24, -0.82, -0.52),
                        r_shin=(-0.18, -0.92, -0.34),
                    ),
                },
                {"label": "recover_idle", "tokens": (7,), **idle_base},
            ],
        },
        # ── 05 DEATH (Instant violent backward-fall supine collapse!) ────────
        {
            "key": "Death",
            "name": "cw_mb_death",
            "title": "05 Death (MotionBricks FP16 · 即刻后仰重坠仰卧倒地 + 6 灯铺地)",
            "context_pose": idle_base,
            "stages": [
                {
                    "label": "lethal_recoil",
                    "tokens": (6,),
                    **make_idle_base(
                        root_xz=(0.0, -0.26),
                        hips_ypr=(-6.0, -24.0, -2.0),
                        chest_ypr=(-10.0, -38.0, -3.0),
                        head_ypr=(-4.0, -48.0, -4.0),
                        r_upper=(-0.82, -0.36, 0.44),
                        r_lower=(-0.76, -0.44, 0.48),
                        l_upper=(0.78, -0.24, 0.58),
                        l_lower=(0.66, 0.08, 0.74),
                        l_thigh=(0.20, -0.68, 0.70),
                        l_shin=(0.16, -0.94, 0.30),
                        r_thigh=(-0.22, -0.74, 0.64),
                        r_shin=(-0.18, -0.96, 0.22),
                    ),
                },
                {
                    "label": "mid_backfall",
                    "tokens": (6,),
                    "ground_all_body": True,
                    "target_min_y": 0.16,
                    **make_idle_base(
                        root_xz=(0.0, -0.72),
                        hips_ypr=(-4.0, -64.0, -2.0),
                        chest_ypr=(-6.0, -72.0, -2.0),
                        head_ypr=(0.0, -68.0, 2.0),
                        r_upper=(-0.86, -0.22, 0.46),
                        r_lower=(-0.84, -0.18, 0.51),
                        l_upper=(0.86, -0.18, 0.48),
                        l_lower=(0.82, -0.10, 0.56),
                        l_thigh=(0.24, -0.36, 0.90),
                        l_shin=(0.22, -0.68, 0.70),
                        r_thigh=(-0.24, -0.40, 0.88),
                        r_shin=(-0.22, -0.72, 0.66),
                    ),
                },
                {
                    "label": "supine_slam",
                    "tokens": (6,),
                    "ground_all_body": True,
                    "target_min_y": 0.11,
                    **make_idle_base(
                        root_xz=(0.0, -1.18),
                        hips_ypr=(0.0, -88.0, 0.0),
                        chest_ypr=(0.0, -88.0, 0.0),
                        head_ypr=(6.0, -80.0, 6.0),
                        r_upper=(-0.92, -0.06, 0.38),
                        r_lower=(-0.95, -0.04, 0.30),
                        r_pole=(0.0, 1.0, 0.1),
                        l_upper=(0.90, -0.06, 0.42),
                        l_lower=(0.94, -0.04, 0.34),
                        l_pole=(0.0, 1.0, 0.1),
                        l_thigh=(0.22, -0.08, 0.97),
                        l_shin=(0.26, -0.18, 0.95),
                        l_knee_pole=(0.15, 1.0, 0.0),
                        r_thigh=(-0.24, -0.08, 0.97),
                        r_shin=(-0.28, -0.18, 0.94),
                        r_knee_pole=(-0.15, 1.0, 0.0),
                    ),
                },
                {
                    "label": "settle_dead",
                    "tokens": (6,),
                    "ground_all_body": True,
                    "target_min_y": 0.10,
                    **make_idle_base(
                        root_xz=(0.0, -1.24),
                        hips_ypr=(2.0, -90.0, 0.0),
                        chest_ypr=(2.0, -90.0, 0.0),
                        head_ypr=(10.0, -82.0, 8.0),
                        r_upper=(-0.94, -0.02, 0.34),
                        r_lower=(-0.96, -0.02, 0.26),
                        r_pole=(0.0, 1.0, 0.1),
                        l_upper=(0.92, -0.02, 0.38),
                        l_lower=(0.95, -0.02, 0.30),
                        l_pole=(0.0, 1.0, 0.1),
                        l_thigh=(0.24, -0.04, 0.97),
                        l_shin=(0.28, -0.10, 0.95),
                        l_knee_pole=(0.15, 1.0, 0.0),
                        r_thigh=(-0.26, -0.04, 0.96),
                        r_shin=(-0.30, -0.10, 0.95),
                        r_knee_pole=(-0.15, 1.0, 0.0),
                    ),
                },
            ],
        },
    ]


def render_5state_sheet(records: List[Dict[str, Any]], out_dir: Path) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    out_dir.mkdir(parents=True, exist_ok=True)
    EDGES = [
        (0, 1), (1, 4), (4, 7), (7, 10),
        (0, 2), (2, 5), (5, 8), (8, 11),
        (0, 3), (3, 6), (6, 9), (9, 12), (12, 15),
        (9, 13), (13, 16), (16, 18), (18, 20),
        (9, 14), (14, 17), (17, 19), (19, 21),
    ]
    R_JOINTS = {2, 5, 8, 11, 14, 17, 19, 21}
    L_JOINTS = {1, 4, 7, 10, 13, 16, 18, 20}

    def project(pts3: np.ndarray, w: int, h: int, cx_ref: float, cz_ref: float, az_deg: float) -> np.ndarray:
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
        u = w * 0.5 + xr * scale
        v = h * 0.56 - yr * scale
        return np.stack([u, v], axis=-1)

    try:
        font_b = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 16)
        font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 13)
    except Exception:
        font_b = font_s = ImageFont.load_default()

    tw, th = 250, 250
    ncols = 6
    nrows = len(records)
    W = ncols * tw + 12
    H = nrows * (th + 26) + 38
    sheet = Image.new("RGB", (W, H), (14, 17, 22))
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 8), "NVIDIA MotionBricks v0.2.0 (SOMA FP16) - ChainWatcher Full 5-State Rebuild (Orange=Right Arm, Cyan=Fist, Green=Contact)", fill=(235, 244, 252), font=font_b)

    for r_idx, rec in enumerate(records):
        j3_all = rec["joints3d"]
        fc_all = rec["foot_contacts"]
        T = len(j3_all)
        fps = rec["fps"]
        y_hdr = 34 + r_idx * (th + 26)
        draw.text((8, y_hdr + 3), f"{rec['title']}  ({T}f / {(T-1)/fps:.2f}s · {sum(rec['gen_ms']):.1f}ms TRT)", fill=(120, 215, 255), font=font_s)
        y_row = y_hdr + 22
        az_deg = 58.0 if rec["key"] in ("Walk", "Chase", "Death") else 22.0
        fracs = (0.50, 0.60, 0.70, 0.80, 0.90, 0.99) if rec["key"] in ("Walk", "Chase") else (0.0, 0.20, 0.40, 0.60, 0.80, 0.98)
        for c_idx, fr in enumerate(fracs):
            fi = min(T - 1, int(round(fr * (T - 1))))
            x0, y0 = 6 + c_idx * tw, y_row
            draw.rectangle((x0, y0, x0 + tw - 1, y0 + th - 1), fill=(20, 24, 30), outline=(44, 52, 62))
            cx_ref = float(j3_all[fi, 0, 0])
            cz_ref = float(j3_all[fi, 0, 2])
            p2 = project(j3_all[fi], tw, th, cx_ref, cz_ref, az_deg)
            for a, b in EDGES:
                col = (245, 152, 66) if (b in R_JOINTS) else ((96, 185, 255) if (b in L_JOINTS) else (235, 240, 246))
                w_l = 4 if (a, b) in ((14, 17), (17, 19), (19, 21)) else 3
                draw.line((x0 + p2[a, 0], y0 + p2[a, 1], x0 + p2[b, 0], y0 + p2[b, 1]), fill=col, width=w_l)
            for idx in range(len(p2)):
                px, py = x0 + p2[idx, 0], y0 + p2[idx, 1]
                r = 5 if idx == 21 else 3
                c = (80, 245, 255) if idx == 21 else (255, 255, 255)
                draw.ellipse((px - r, py - r, px + r, py + r), fill=c)
            for ci, ji in enumerate((7, 10, 8, 11)):
                if fc_all is not None and fc_all[fi, ci] > 0.5:
                    px, py = x0 + p2[ji, 0], y0 + p2[ji, 1]
                    draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(72, 235, 128))
            draw.text((x0 + 6, y0 + 5), f"{fi/fps:.2f}s (f{fi})", fill=(210, 224, 236), font=font_s)

    sheet_path = out_dir / "PREVIEW_cw_mb_full5_skeleton_sheet.png"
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

    specs = get_full_suite_specs()
    records = []
    prov_items = []

    with MotionBricksSOMAEngine(SOMA_N1_FP16_ONNX_PATH, build_options=opts) as engine, wp.ScopedStream(engine.stream):
        context = engine.create_input(skel)
        target = engine.create_input(skel)
        output = engine.create_output(skel)

        for spec in specs:
            all_poses: List[np.ndarray] = []
            all_fc: List[np.ndarray] = []
            gen_ms: List[float] = []
            stage_info: List[Dict[str, Any]] = []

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

            item = {
                "key": spec["key"],
                "name": spec["name"],
                "title": spec["title"],
                "npz_path": str(out_npz),
                "bvh_path": str(out_bvh),
                "total_gen_ms": round(sum(gen_ms), 2),
                "stages": stage_info,
                "roundtrip_max_err": float(f"{rt_err:.3e}"),
                **metrics,
            }
            prov_items.append(item)
            records.append({
                "key": spec["key"],
                "name": spec["name"],
                "title": spec["title"],
                "joints3d": joints3d_22,
                "foot_contacts": merged_fc,
                "fps": float(MODEL_SAMPLE_RATE),
                "gen_ms": gen_ms,
            })
            print(f"[MotionBricks OK] {spec['key']:5s} ({spec['name']}): {metrics['frames']}f ({metrics['duration_sec']}s), "
                  f"TRT={sum(gen_ms):.1f}ms, disp={metrics['root_displacement_m']}m, slide={metrics['foot_slide_cm_s']}cm/s, rt={rt_err:.2e}", flush=True)

    sheet_path = render_5state_sheet(records, OUT_REV_DIR)
    prov = {
        "monster": "ChainWatcher",
        "suite": "MotionBricks_FullSuite_20261216",
        "engine": "NVIDIA MotionBricks v0.2.0 (MotionBricks-SOMA-RP-v1 FP16 TensorRT)",
        "license": "NVIDIA Open Model Agreement (commercial OK; 0 demo BVHs used)",
        "preview_sheet": str(sheet_path),
        "clips": prov_items,
    }
    (OUT_SRC_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_REV_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[DONE] 5-State Skeleton Sheet: {sheet_path}", flush=True)


if __name__ == "__main__":
    main()
