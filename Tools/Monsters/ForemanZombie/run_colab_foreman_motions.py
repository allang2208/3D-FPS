"""Batch driver for generating all 7 ForemanZombie actions via Colab HY-Motion 1.0 Lite / 1B.

Outputs 4 seed variants + contact sheet PNG + GIF + interactive 3D HTML per action under:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForemanZombie/ColabMotion_R1/<prefix>/
And mirrors review previews into:
  F:/FPSGAMEData/ArtReviews/ForemanZombie/ColabMotion_R1/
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
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie\ColabMotion_R1")
REV_ROOT = Path(r"F:\FPSGAMEData\ArtReviews\ForemanZombie\ColabMotion_R1")

ACTIONS = [
    (
        "foreman_idle",
        3.8,
        201,
        "A heavy hulking man stands firmly in a wide menacing stance with broad shoulders hunched slightly forward, holding a whip handle low in his right hand at his side while his thick left arm hangs ready, breathing heavily and slowly turning his head left and right.",
    ),
    (
        "foreman_walk",
        2.8,
        202,
        "A massive heavy hulking man walks forward with slow stomping plodding strides, broad shoulders and heavy belly swaying deliberately with each stomp, right arm hanging low carrying a whip handle and left arm swinging heavily.",
    ),
    (
        "foreman_whip",
        2.0,
        203,
        "A heavy hulking man stands planted firmly in a wide stance, twists his torso right and swings his right arm high behind his right shoulder to wind up a bullwhip, then whips the right arm violently forward and diagonally down across his body in a fierce crack, and recovers to guard.",
    ),
    (
        "foreman_howl",
        2.6,
        204,
        "A massive hulking brute plants both feet wide, throws his head back and puffs his chest out while raising his clenched left fist high above his head in a furious rallying warcry roar, shaking the raised left fist powerfully while keeping the right arm low, then lowers his arm.",
    ),
    (
        "foreman_hit",
        1.4,
        205,
        "A heavy hulking man gets struck hard in the chest, snapping his upper torso and head backward while bracing his wide legs with a heavy flinch, arms jolting slightly outward, then quickly snapping back to an aggressive guard.",
    ),
    (
        "foreman_stagger",
        2.8,
        206,
        "A dazed heavy hulking man staggers unsteadily in place with knees buckled wide, head drooping and rolling slowly, thick torso swaying heavily side to side and arms hanging limp while struggling to stay upright.",
    ),
    (
        "foreman_death",
        2.4,
        207,
        "A massive heavy man reels backward from a fatal chest impact, arching his spine back, stumbling two heavy steps backward with arms flailing outward, then collapsing heavily backward flat onto the ground and lying still.",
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
                sys.executable, "-X", "utf8", str(CLIENT),
                "--url", args.url,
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
            for base in (act_dir, cand_dir):
                src_f = base / pat
                if src_f.exists():
                    shutil.copy2(src_f, REV_ROOT / pat)
                    break
        for html_f in (act_dir / "Candidates").glob("*.html"):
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
    print(f"\nALL {len(summary)} FOREMAN ACTIONS GENERATED IN {time.time() - t_all:.1f}s!", flush=True)


if __name__ == "__main__":
    main()
