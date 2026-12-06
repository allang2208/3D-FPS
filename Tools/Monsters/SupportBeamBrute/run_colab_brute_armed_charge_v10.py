"""Generate fresh HY-Motion 1.0 candidates for SupportBeamBrute V10 ArmedCharge via user's Colab Motion GPU Worker.

Targets the user's exact critique of the legacy procedural ArmedCharge:
  - Replaces synthetic sine-wave leg motion & locked zombie-straight arms with real neural heavy bull-rush biomechanics.
  - Emphasizes fluid weight transfer, heavy pounding strides, deep forward momentum, power-braced elbows, and crushing skid-brake follow-through.

Usage:
  python Tools/Monsters/SupportBeamBrute/run_colab_brute_armed_charge_v10.py --tunnel-url https://<live>.trycloudflare.com [--engine hymotion_lite|hymotion_1b]
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

CLIENT = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline\colab_motion_client.py")
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\ColabMotion_ArmedCharge_V10")

JOBS = [
    (
        "charge_v10_ram_lean",
        "A heavy muscular man holding a thick horizontal beam with both hands in front of his chest crouches low, leans deeply forward, and charges straight ahead in heavy powerful stomping strides with strong hip weight drop, then thrusts both arms forward in a crushing ram impact and skids to a braced stop.",
        4.0,
        101,
    ),
    (
        "charge_v10_juggernaut",
        "A massive heavy man gripping a heavy wooden log horizontally across his chest drops his shoulders, steps back to brace, and charges forward in slow thunderous heavy-footed strides leaning forward with driving knees and upper body momentum, then drives forward forcefully and plants his front foot hard to brake.",
        4.0,
        202,
    ),
    (
        "charge_v10_low_drive",
        "A large heavy person bends his knees deeply, holds a thick heavy horizontal bar forward with both bent elbows braced tightly, and bull-rushes straight forward with wide heavy stomping steps and grounded torso sway, finishing with an explosive forward push and heavy staggered braking step.",
        4.0,
        303,
    ),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tunnel-url", default="", help="Live trycloudflare HTTPS URL printed by Colab Motion Cell 3 (never stored in repo)")
    ap.add_argument("--engine", default="hymotion_1b", choices=["hymotion_lite", "hymotion_1b"])
    ap.add_argument("--num-variants", type=int, default=3)
    args = ap.parse_args()

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    url = args.tunnel_url.strip()
    if url:
        env["COLAB_MOTION_URL"] = url

    for prefix, prompt, dur, seed in JOBS:
        job_dir = OUT_ROOT / prefix
        job_dir.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, str(CLIENT)]
        if url:
            cmd.extend(["--url", url])
        cmd.extend([
            "generate",
            "--engine", args.engine,
            "--prompt", prompt,
            "--duration", str(dur),
            "--num-variants", str(args.num_variants),
            "--seed", str(seed),
            "--prefix", prefix,
            "--out-dir", str(job_dir),
            "--transport", "http",
        ])
        print(f"\n=== Running {prefix} ({args.engine}, {dur}s x {args.num_variants}) ===", flush=True)
        r = subprocess.run(cmd, env=env)
        if r.returncode != 0:
            raise SystemExit(f"Job {prefix} failed with exit {r.returncode}")

    print(f"\nALL_ARMED_CHARGE_V10_CANDIDATES_DONE -> {OUT_ROOT}", flush=True)


if __name__ == "__main__":
    main()
