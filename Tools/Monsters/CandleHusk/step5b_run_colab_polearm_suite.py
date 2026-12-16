"""
Step 5b: Generate CandleHusk Dedicated 5-Group Two-Handed Polearm Animation Suite via Colab HY-Motion 1.0-Lite.

Replaces the borrowed dual-wield LanternHusk animations (stiff wide-open arms & short-hook cross-body clipping)
with a unified, physically grounded 180 cm two-handed polearm candelabra locomotion & combat moveset:
  1. 04_polearm_idle     (4.0s x 4): Hunched ready stance, diagonal 2H staff grip across front, slow breathing & weight sway
  2. 05_polearm_walk     (3.2s x 4): Deliberate straight-forward heavy walk holding staff diagonally across waist with both hands
  3. 06_polearm_chase    (3.0s x 4): Aggressive hunched forward pursuit carrying staff low & horizontal with both hands
  4. 07_polearm_sweep    (2.6s x 4): Wide horizontal two-handed polearm sweeping strike (right -> left) replacing RightHookSlash
  5. 08_polearm_orb_cast (2.8s x 4): Steady 2H upright staff brace -> head-back arcane charge -> sharp forward head-snap orb cast

Storage compliance (WORKFLOW.md §4.1 & ue5-motion-workflow/SKILL.md):
  - Raw candidates (.npz / .bvh / provenance.json):
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/ColabMotion_20261215/<folder>/
  - Curated review sheets / GIFs / 3D HTML / summary JSON:
      F:/FPSGAMEData/ArtReviews/CandleHusk/ColabMotion_20261215/
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

CLIENT = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline\colab_motion_client.py")
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk\ColabMotion_20261215")
REV_ROOT = Path(r"F:\FPSGAMEData\ArtReviews\CandleHusk\ColabMotion_20261215")

JOBS = [
    {
        "folder": "04_polearm_idle",
        "prefix": "ch_idle",
        "cn_name": "D 组 · 专属双手斜持长柄待机（4.0s）",
        "duration": 4.0,
        "num_variants": 4,
        "seed": 1101,
        "guidance": 5.3,
        "prompt": (
            "A hunched heavy guardian stands in a ready combat stance gripping a long staff "
            "diagonally across the front of the body with both hands, right hand higher near the chest "
            "and left hand lower near the left hip, breathing slowly with subtle eerie torso sway and natural weight shift."
        ),
    },
    {
        "folder": "05_polearm_walk",
        "prefix": "ch_walk",
        "cn_name": "E 组 · 双手斜持长柄沉步巡逻走（3.2s）",
        "duration": 3.2,
        "num_variants": 4,
        "seed": 1151,
        "guidance": 5.3,
        "prompt": (
            "A heavy hunched figure walks steadily straight forward at a deliberate pace, "
            "gripping a long heavy staff diagonally across the front of the waist with both hands, "
            "right hand forward and left hand back near the left hip, shoulders rolling naturally with each heavy step."
        ),
    },
    {
        "folder": "06_polearm_chase",
        "prefix": "ch_chase",
        "cn_name": "F 组 · 双手压低长柄快步追击（3.0s）",
        "duration": 3.0,
        "num_variants": 4,
        "seed": 1201,
        "guidance": 5.4,
        "prompt": (
            "A hunched guardian jogs briskly straight forward in an aggressive pursuit, "
            "leaning forward and gripping a long staff low and horizontally with both hands across the waist, "
            "right hand forward and left hand behind near the left hip, driving forward with purposeful heavy strides."
        ),
    },
    {
        "folder": "07_polearm_sweep",
        "prefix": "ch_sweep",
        "cn_name": "G 组 · 双手长柄宽弧横向劈扫（2.6s）",
        "duration": 2.6,
        "num_variants": 4,
        "seed": 1251,
        "guidance": 5.5,
        "prompt": (
            "From a hunched two-handed guard gripping a long staff horizontally at waist height "
            "with right hand forward and left hand behind, a fighter coils the torso to the right, "
            "steps forward and drives both arms in a powerful wide horizontal sweeping strike from right to left, then recovers to guard."
        ),
    },
    {
        "folder": "08_polearm_orb_cast",
        "prefix": "ch_orb_cast",
        "cn_name": "H 组 · 双手稳持长柄仰头蓝球施法（2.8s）",
        "duration": 2.8,
        "num_variants": 4,
        "seed": 1301,
        "guidance": 5.4,
        "prompt": (
            "A hunched guardian grips a tall upright staff firmly in front of the right side "
            "with both hands planted steady at chest height, slowly arches the upper back "
            "and tilts the head backward to channel energy, then snaps the head violently forward to launch a blast, returning to guard."
        ),
    },
]


def run_job(job: dict, engine: str) -> dict:
    out_dir = SRC_ROOT / job["folder"]
    out_dir.mkdir(parents=True, exist_ok=True)
    pfx = job["prefix"]
    cands = sorted((out_dir / "Candidates").glob(f"{pfx}_v*.npz")) if (out_dir / "Candidates").exists() else []
    if len(cands) >= job["num_variants"] and (out_dir / "provenance.json").exists():
        print(f"[SKIP] {job['folder']} already has {len(cands)} candidates.", flush=True)
        return {"folder": job["folder"], "status": "cached"}

    cmd = [
        sys.executable,
        str(CLIENT),
        "generate",
        "--engine", engine,
        "--prompt", job["prompt"],
        "--duration", str(job["duration"]),
        "--num-variants", str(job["num_variants"]),
        "--seed", str(job["seed"]),
        "--guidance-scale", str(job["guidance"]),
        "--prefix", pfx,
        "--out-dir", str(out_dir),
        "--timeout-sec", "600",
    ]
    print(f"\n>>> [{job['folder']}] {job['cn_name']}", flush=True)
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    elapsed = time.time() - t0
    if proc.returncode != 0:
        print(proc.stdout[-1200:], flush=True)
        print(proc.stderr[-1200:], flush=True)
        raise RuntimeError(f"Colab generation failed for {job['folder']} (rc={proc.returncode})")
    print(f"    OK in {elapsed:.1f}s", flush=True)
    return {"folder": job["folder"], "status": "generated", "elapsed_sec": round(elapsed, 1)}


def copy_reviews() -> list[dict]:
    REV_ROOT.mkdir(parents=True, exist_ok=True)
    summary = []
    for job in JOBS:
        out_dir = SRC_ROOT / job["folder"]
        cdir = out_dir / "Candidates"
        pfx = job["prefix"]
        sheet = cdir / f"PREVIEW_{pfx}_sheet.png"
        gif = cdir / f"PREVIEW_{pfx}.gif"
        html = cdir / f"{pfx}_preview.html"
        dst_sheet = REV_ROOT / f"PREVIEW_{pfx}_sheet.png"
        dst_gif = REV_ROOT / f"PREVIEW_{pfx}.gif"
        dst_html = REV_ROOT / f"{pfx}_preview.html"
        for src, dst in ((sheet, dst_sheet), (gif, dst_gif), (html, dst_html)):
            if src.exists():
                shutil.copy2(src, dst)
        summary.append(
            {
                "folder": job["folder"],
                "prefix": pfx,
                "cn_name": job["cn_name"],
                "duration": job["duration"],
                "sheet": str(dst_sheet) if dst_sheet.exists() else "",
                "gif": str(dst_gif) if dst_gif.exists() else "",
                "html": str(dst_html) if dst_html.exists() else "",
                "variants": [p.name for p in sorted(cdir.glob(f"{pfx}_v*.npz"))],
            }
        )
    out_json = REV_ROOT / "colab_polearm_suite_summary.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSUMMARY_JSON: {out_json}", flush=True)
    return summary


def main() -> None:
    engine = sys.argv[1] if len(sys.argv) > 1 else "hymotion_lite"
    results = []
    for job in JOBS:
        results.append(run_job(job, engine))
    copy_reviews()
    print("\nCANDLEHUSK_COLAB_POLEARM_SUITE=PASS", flush=True)


if __name__ == "__main__":
    main()
