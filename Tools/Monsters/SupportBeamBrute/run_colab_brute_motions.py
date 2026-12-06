"""Batch driver for generating all 10 dual-phase SupportBeamBrute actions via Colab HY-Motion 1.0.

All prompts are crisp single-intent athletic biomechanics (<55 words) matching legacy game-dev action sheets:
  Phase 1 (Armed with horizontal timber beam):
    1. brute_armed_idle    (3.6s) - heavy hunched wide stance gripping horizontal timber beam across lower chest
    2. brute_armed_walk    (2.4s) - slow heavy plodding walk carrying heavy horizontal beam with both hands
    3. brute_beam_thrust   (2.0s) - pull beam slightly back then lunge forward ramming both hands straight ahead
    4. brute_beam_break    (2.8s) - beam snaps across chest, recoil holding two halves, violently fling both arms outward, roar
  Phase 2 (Enraged empty-handed):
    5. brute_unarmed_idle  (3.2s) - enraged heavy hunched breathing stance with massive clenched fists
    6. brute_unarmed_walk  (2.0s) - fast heavy aggressive forward gorilla-like stride swinging huge arms
    7. brute_unarmed_slam  (1.8s) - clasp both fists high overhead then violently slam both fists down to ground
  Shared reactions:
    8. brute_hit           (1.0s) - heavy upper-torso flinch backward from chest impact then recover
    9. brute_stagger       (2.2s) - heavy dizzy staggering sway holding stance before recovering
   10. brute_death         (2.2s) - stagger backward heavily and collapse sideways onto ground completely flat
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
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\ColabMotion_R1")
REV_ROOT = Path(r"F:\FPSGAMEData\ArtReviews\SupportBeamBrute\V1_20261205\ColabMotion_R1")

ACTIONS = [
    (
        "brute_armed_idle",
        3.6,
        701,
        "A massive heavy man stands in a wide hunched stance holding a thick heavy horizontal timber log with both hands across his lower chest, breathing heavily with slow shoulder heaves and subtle weight shift before returning to the starting pose.",
    ),
    (
        "brute_armed_walk",
        2.4,
        702,
        "A massive heavy man walks forward slowly with heavy lumbering footsteps and wide planted stance, gripping a heavy horizontal wooden beam tightly with both hands in front of his waist while his heavy shoulders sway slightly with each step.",
    ),
    (
        "brute_beam_thrust",
        2.0,
        703,
        "A massive heavy man holds a heavy horizontal log with both hands across his chest, pulls both elbows back slightly to wind up, then lunges forward with a powerful left step and violently rams both arms straight forward at chest height like a battering ram before pulling back.",
    ),
    (
        "brute_beam_break",
        2.8,
        704,
        "A massive man holds a heavy bar with both hands in front of his chest, suddenly jerks apart as it snaps in half, stares down holding a broken half in each hand, then violently flings both arms wide outward to the sides to throw both pieces away and clenches his fists angrily.",
    ),
    (
        "brute_unarmed_idle",
        3.2,
        705,
        "A massive enraged muscular man stands in a wide hunched fighting stance with thick arms hanging slightly forward and heavy clenched fists, breathing heavily with angry chest heaves and shifting weight from foot to foot.",
    ),
    (
        "brute_unarmed_walk",
        2.0,
        706,
        "A massive heavy muscular brute charges forward briskly with powerful heavy aggressive strides, torso leaned forward, thick muscular arms swinging heavily at his sides with clenched fists.",
    ),
    (
        "brute_unarmed_slam",
        1.8,
        707,
        "A massive muscular brute steps forward heavily, raises both clenched fists high overhead together with torso arched back, then violently slams both fists straight down toward the ground in a crushing double-handed smash before rising back to stance.",
    ),
    (
        "brute_hit",
        1.0,
        708,
        "A massive heavy man takes a hard impact to the chest, reels his upper torso and head sharply backward while bracing his wide feet firmly on the ground, then steadies forward.",
    ),
    (
        "brute_stagger",
        2.2,
        709,
        "A massive heavy man is stunned and dizzy, swaying heavily side to side with drooping shoulders and heavy arms hanging low, taking one unsteady stumble step before regaining balance.",
    ),
    (
        "brute_death",
        2.2,
        710,
        "A massive heavy man takes a fatal blow, staggers backward one heavy step, drops heavily onto his knees and collapses sideways flat onto the ground, lying completely motionless.",
    ),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="", help="Live trycloudflare HTTPS URL (never hardcoded in repo)")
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
        sheet = cand_dir / f"PREVIEW_{prefix}_sheet.png"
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
            for base_d in (cand_dir, act_dir):
                src_f = base_d / pat
                if src_f.exists():
                    shutil.copy2(src_f, REV_ROOT / pat)
                    break
        summary.append({
            "prefix": prefix,
            "duration_s": dur,
            "seed": seed,
            "sheet": str(REV_ROOT / f"PREVIEW_{prefix}_sheet.png"),
            "gif": str(REV_ROOT / f"PREVIEW_{prefix}.gif"),
            "candidates_dir": str(cand_dir),
        })

    (OUT_ROOT / "batch_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nALL SUPPORT BEAM BRUTE MOTIONS DONE in {time.time() - t_all:.1f}s -> {REV_ROOT}", flush=True)


if __name__ == "__main__":
    main()
