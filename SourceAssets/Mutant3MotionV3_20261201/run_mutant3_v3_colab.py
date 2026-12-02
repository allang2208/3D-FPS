"""Batch Colab HY-Motion 1.0 generator + Mutant3 60fps Retarget/Claw-Polish/GIF runner.

Usage once Colab Motion Studio is online:
  python run_mutant3_v3_colab.py --url https://xxxx.trycloudflare.com --token <TOKEN> [--engine hymotion_1b]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

BATCH_DIR = Path(__file__).resolve().parent
SPEC_PATH = BATCH_DIR / "mutant3_batch_spec.json"
CLIENT_PY = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline\colab_motion_client.py")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True)
    p.add_argument("--token", required=True)
    p.add_argument("--engine", default="hymotion_1b", choices=["hymotion_1b", "hymotion_lite"])
    p.add_argument("--clips", default="", help="Comma-separated subset of clip names (default all 11)")
    p.add_argument("--num-variants", type=int, default=0, help="Override num_variants per clip (0 = spec default)")
    args = p.parse_args()

    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    wanted = {c.strip() for c in args.clips.split(",") if c.strip()} if args.clips else None

    for clip in spec["clips"]:
        name = clip["name"]
        if wanted and name not in wanted:
            continue
        out_dir = BATCH_DIR / "RawColab" / name
        nvar = args.num_variants if args.num_variants > 0 else int(clip.get("num_variants", 2))
        cmd = [
            sys.executable,
            str(CLIENT_PY),
            "--url",
            args.url,
            "--token",
            args.token,
            "generate",
            "--engine",
            args.engine,
            "--prompt",
            clip["prompt"],
            "--duration",
            str(clip["gen_duration"]),
            "--num-variants",
            str(nvar),
            "--seed",
            str(clip["seed"]),
            "--prefix",
            f"m3_{name}",
            "--out-dir",
            str(out_dir),
        ]
        print(f"\n=== Generating {name} ({clip['gen_duration']}s x {nvar}) ===", flush=True)
        subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
