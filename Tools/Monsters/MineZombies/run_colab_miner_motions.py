"""Batch driver for generating all 10 MinerZombie & LanternMinerZombie actions via Colab HY-Motion 1.0 Lite.

Writes 4 seed variants + contact sheet PNG + GIF + interactive 3D HTML per action under:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MineZombies/ColabMotion_R1/<prefix>/
And mirrors all PREVIEW_*_sheet.png + PREVIEW_*.gif into:
  F:/FPSGAMEData/ArtReviews/MineZombies/ColabMotion_R1/
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

CLIENT = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline\colab_motion_client.py")
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\ColabMotion_R1")
REV_ROOT = Path(r"F:\FPSGAMEData\ArtReviews\MineZombies\ColabMotion_R1")

ACTIONS = [
    (
        "miner_idle",
        3.8,
        101,
        "A hunched zombie stands unsteadily with knees slightly bent, holding a heavy tool in the right hand down at the side, slowly swaying the torso and turning the head left and right before settling back to the same hunched stance.",
    ),
    (
        "miner_walk",
        2.8,
        102,
        "A hunched zombie walks forward with a heavy limping gait, dragging the left foot slightly, shoulders hunched forward, right arm hanging low carrying a heavy tool while left arm swings loosely, repeating steady limping steps.",
    ),
    (
        "miner_attack",
        2.2,
        103,
        "A person grips a heavy long-handled pickaxe with the right hand, steps forward with the left foot, lifts the right arm high overhead behind the head to wind up, swings forcefully straight down into a heavy smash, then recovers to a hunched stance.",
    ),
    (
        "lantern_idle",
        3.8,
        104,
        "A hunched person stands steadily with knees slightly bent, holding the left hand raised forward at chest height carrying a hanging lantern while the right hand holds a heavy hammer low at the side, breathing heavily and turning the head left and right.",
    ),
    (
        "lantern_walk",
        2.8,
        105,
        "A hunched person walks forward with heavy deliberate limping steps, keeping the left hand raised forward at chest height steadily carrying a hanging lantern while the right arm hangs low carrying a short hammer at the side.",
    ),
    (
        "lantern_slam",
        2.0,
        106,
        "A person keeps the left hand raised near chest height holding a lantern, steps forward and lifts the right arm holding a heavy short hammer high above the right shoulder, smashes the hammer forcefully downward in front, then returns to standing guard.",
    ),
    (
        "lantern_throw",
        2.0,
        107,
        "A person keeps the right arm holding a hammer low at the side, draws the left arm back behind the left shoulder while twisting the torso left, steps forward with the right foot and whips the left arm forcefully forward to throw a heavy object straight ahead, then recovers.",
    ),
    (
        "miner_hit",
        1.4,
        108,
        "A hunched person gets struck hard in the chest, snapping the upper torso and head backward while stumbling one half-step back and flinging both arms slightly outward, then quickly regains balance in a hunched stance.",
    ),
    (
        "miner_stagger",
        2.8,
        109,
        "A dazed person staggers unsteadily in place with knees buckled, head drooping and rolling slowly, torso swaying side to side and arms hanging heavy while struggling to stay upright.",
    ),
    (
        "miner_death",
        2.4,
        110,
        "A person reels backward from a fatal impact to the chest, arching the spine backward, stumbling two steps back with arms flailing outward, then collapses limply backward onto the ground and lies still.",
    ),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--engine", default="hymotion_lite")
    ap.add_argument("--num-variants", type=int, default=4)
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    REV_ROOT.mkdir(parents=True, exist_ok=True)

    summary = []
    t_all = time.time()
    for prefix, dur, seed, prompt in ACTIONS:
        if args.only and prefix not in args.only:
            continue
        act_dir = OUT_ROOT / prefix
        cand_dir = act_dir / "Candidates"
        sheet = act_dir / f"PREVIEW_{prefix}_sheet.png"
        existing_npz = list(cand_dir.glob(f"{prefix}_v*.npz")) if cand_dir.exists() else []
        if sheet.exists() and len(existing_npz) >= args.num_variants:
            print(f"[SKIP] {prefix}: already generated ({len(existing_npz)} variants)", flush=True)
        else:
            print(f"\n=== Generating {prefix} ({dur}s x {args.num_variants} variants, seed={seed}) ===", flush=True)
            t0 = time.time()
            cmd = [
                sys.executable,
                "-X",
                "utf8",
                str(CLIENT),
                "--url",
                args.url,
                "generate",
                "--engine",
                args.engine,
                "--transport",
                "http",
                "--prompt",
                prompt,
                "--duration",
                str(dur),
                "--num-variants",
                str(args.num_variants),
                "--seed",
                str(seed),
                "--prefix",
                prefix,
                "--out-dir",
                str(act_dir),
            ]
            res = subprocess.run(cmd, check=False)
            if res.returncode != 0:
                raise RuntimeError(f"Generation failed for {prefix} (exit {res.returncode})")
            print(f"[OK] {prefix} completed in {time.time() - t0:.1f}s", flush=True)

        # Mirror visual review artifacts cleanly into F:/FPSGAMEData/ArtReviews/MineZombies/ColabMotion_R1/
        for pat in (f"PREVIEW_{prefix}_sheet.png", f"PREVIEW_{prefix}.gif"):
            src_f = act_dir / pat
            if src_f.exists():
                shutil.copy2(src_f, REV_ROOT / pat)
        for html_f in (act_dir / "Candidates").glob("*.html"):
            shutil.copy2(html_f, REV_ROOT / html_f.name)

        summary.append(
            {
                "prefix": prefix,
                "duration_s": dur,
                "seed": seed,
                "sheet": str(REV_ROOT / f"PREVIEW_{prefix}_sheet.png"),
                "gif": str(REV_ROOT / f"PREVIEW_{prefix}.gif"),
                "candidates_dir": str(cand_dir),
            }
        )

    (OUT_ROOT / "batch_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nALL {len(summary)} ACTIONS GENERATED IN {time.time() - t_all:.1f}s!", flush=True)


if __name__ == "__main__":
    main()
