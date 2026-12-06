"""Batch driver for generating all 5 DemolisherMinerZombie actions via Colab HY-Motion 1.0.

Actions (each 4 seed variants + PREVIEW_*_sheet.png + PREVIEW_*.gif + 3D interactive HTML):
  1. demolisher_idle           (3.8s) - hunched miner holding dynamite bundle in right hand, guarding waist satchel
  2. demolisher_walk           (2.8s) - heavy cautious limping jog/walk carrying dynamite bundle low in right hand
  3. demolisher_throw          (1.9s) - 3-beat: draw from right-hip satchel & spark fuse -> windup -> high overhand lob -> recover
  4. demolisher_shove          (1.6s) - Plan A close-quarters short-range forearm/dynamite bash & shove knockback -> step guard
  5. demolisher_death_detonate (1.7s) - fatal stagger -> collapse to knees clutching waist/chest dynamite rig in convulsion

Writes candidates to F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DemolisherMiner/ColabMotion_R1/<prefix>/
Mirrors review previews to F:/FPSGAMEData/ArtReviews/DemolisherMiner/V1_20261205/ColabMotion_R1/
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
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\ColabMotion_R1")
REV_ROOT = Path(r"F:\FPSGAMEData\ArtReviews\DemolisherMiner\V1_20261205\ColabMotion_R1")

ACTIONS = [
    (
        "demolisher_idle",
        3.8,
        201,
        "A hunched zombie stands with knees slightly bent, holding a heavy bundle in the right hand down near the right thigh while keeping the left hand hovering cautiously near the waist belt, swaying slightly and scanning left and right before settling back to the same hunched stance.",
    ),
    (
        "demolisher_walk",
        2.8,
        202,
        "A hunched zombie walks forward briskly with a heavy limping gait, dragging the left foot slightly, shoulders hunched forward, carrying a compact heavy bundle in the right hand clear of the right hip while the left arm swings loosely for balance.",
    ),
    (
        "demolisher_throw",
        2.0,
        203,
        "A person reaches the right hand to the right hip pouch, brings both hands briefly together near the chest to spark a fuse, steps forward with the left foot, pulls the right arm high back over the right shoulder, whips the right arm forcefully forward in a high overhand throw, then recovers to a hunched stance.",
    ),
    (
        "demolisher_shove_v2a",
        2.0,
        401,
        "A person stands facing forward, steps forward heavily with the left foot, bends both elbows near the chest, and violently shoves straight forward with both hands outstretched at chest height to push an attacker far back, holding the forward push briefly before stepping back into stance.",
    ),
    (
        "demolisher_shove_v2b",
        2.0,
        402,
        "A person stands facing forward, twists the torso back slightly to wind up, lunges powerfully forward with a heavy left step and drives the left shoulder and left forearm straight forward in a violent close-range shove to knock an enemy back, then recovers back to stance.",
    ),
    (
        "demolisher_death_detonate",
        1.7,
        205,
        "A person reels backward from a heavy impact to the chest, staggers and drops hard onto both knees, hunches forward tightly clutching both hands over the stomach and waist belt while trembling and convulsing violently.",
    ),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None, help="Optional explicit Colab tunnel URL (overrides Drive discovery)")
    ap.add_argument("--engine", default="hymotion_lite", choices=["hymotion_1b", "hymotion_lite"])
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
            cmd = [sys.executable, "-X", "utf8", str(CLIENT)]
            if args.url:
                cmd += ["--url", args.url]
            cmd += [
                "generate",
                "--engine", args.engine,
                "--transport", "http",
                "--prompt", prompt,
                "--duration", str(dur),
                "--num-variants", str(args.num_variants),
                "--seed", str(seed),
                "--prefix", prefix,
                "--out-dir", str(act_dir),
            ]
            res = subprocess.run(cmd, check=False)
            if res.returncode != 0:
                raise RuntimeError(f"Generation failed for {prefix} (exit {res.returncode})")
            print(f"[OK] {prefix} completed in {time.time() - t0:.1f}s", flush=True)

        for pat in (f"PREVIEW_{prefix}_sheet.png", f"PREVIEW_{prefix}.gif"):
            for base_d in (cand_dir, act_dir):
                src_f = base_d / pat
                if src_f.exists():
                    shutil.copy2(src_f, REV_ROOT / pat)
                    break
        if cand_dir.exists():
            for html_f in cand_dir.glob("*.html"):
                shutil.copy2(html_f, REV_ROOT / html_f.name)

        summary.append({
            "prefix": prefix,
            "duration_s": dur,
            "seed": seed,
            "sheet": str(REV_ROOT / f"PREVIEW_{prefix}_sheet.png"),
            "gif": str(REV_ROOT / f"PREVIEW_{prefix}.gif"),
            "candidates_dir": str(cand_dir),
        })

    (OUT_ROOT / "batch_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nALL DEMOLISHER COLAB MOTIONS DONE in {time.time() - t_all:.1f}s -> {REV_ROOT}")


if __name__ == "__main__":
    main()
