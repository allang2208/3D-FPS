"""Step 2: Batch-generate all 5 ChainWatcher Base State-Machine Motion Groups via Colab HY-Motion 1.0-Lite.

Scope: Base locomotion & reaction suite ONLY (Idle / Walk / Chase / Hit / Death).
Attacks are intentionally deferred per user instruction ("攻击方式后续开发").

Storage compliance (WORKFLOW.md §4.1):
  - Raw candidates / .npz / .bvh / provenance.json:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/ColabMotion_20261216/<group>/
  - Curated review sheets / GIFs / 3D HTML / summary JSON:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/ColabMotion_20261216/
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List

CLIENT = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline\colab_motion_client.py")
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\ColabMotion_20261216")
REV_ROOT = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\ColabMotion_20261216")

JOBS: List[Dict] = [
    {
        "folder": "01_idle",
        "prefix": "cw_idle",
        "cn_name": "01 待机（驼背重呼吸·右拳垂提重物）",
        "duration": 4.0,
        "seed": 1101,
        "guidance": 5.2,
        "prompt": (
            "A tall heavy hunched man stands with feet planted wide and knees slightly bent, "
            "upper back curved forward, holding a heavy hanging object down in his right hand "
            "slightly outward away from his right thigh while his left arm hangs loose and slightly raised in front, "
            "swaying slowly with heavy labored breathing and subtle slow head turning."
        ),
    },
    {
        "folder": "02_walk",
        "prefix": "cw_walk",
        "cn_name": "02 巡逻行走（沉重蹒跚步·右臂外提灯串）",
        "duration": 4.0,
        "seed": 1201,
        "guidance": 5.2,
        "prompt": (
            "A tall heavy hunched man walks slowly straight forward with lumbering weighty footsteps, "
            "shoulders stooped and knees slightly bent, holding a heavy hanging object down in his right hand "
            "slightly outward to the right side away from his leg while his left arm swings slowly and heavily at his side."
        ),
    },
    {
        "folder": "03_chase",
        "prefix": "cw_chase",
        "cn_name": "03 追击快步（巨汉压低大步逼近）",
        "duration": 3.2,
        "seed": 1301,
        "guidance": 5.2,
        "prompt": (
            "A massive heavy hunched man strides rapidly straight forward in a powerful menacing loping run, "
            "leaning his broad upper torso forward, gripping a heavy hanging weight in his right hand held slightly outward "
            "to the right side to clear his thigh while his left arm pumps aggressively with heavy pounding footsteps."
        ),
    },
    {
        "folder": "04_hit",
        "prefix": "cw_hit",
        "cn_name": "04 受击硬直（重创后仰踉跄）",
        "duration": 1.8,
        "seed": 1401,
        "guidance": 5.2,
        "prompt": (
            "Standing in a wide heavy hunched stance holding a heavy object down in his right hand, "
            "a massive man is struck hard in the upper chest and head, jolting his head and broad shoulders backward "
            "while bracing his right arm outward and taking one heavy staggering step back before planting his feet and recovering balance."
        ),
    },
    {
        "folder": "05_death_backfall",
        "prefix": "cw_death_backfall",
        "cn_name": "05 死亡倒地（重创后仰仰天倒地）",
        "duration": 2.8,
        "seed": 1601,
        "guidance": 5.4,
        "prompt": (
            "From a wide heavy hunched standing stance holding a heavy weight down in his right hand, "
            "a massive man is blasted squarely in the chest, snapping his head and upper torso violently backward, "
            "staggering half a step back as his legs give out, falling heavily straight backward onto his back "
            "with both arms flung out to the sides, and lying completely flat face-up motionless on the ground."
        ),
    },
]


def run_job(job: Dict, engine: str = "hymotion_lite", num_variants: int = 4) -> Dict:
    out_dir = SRC_ROOT / job["folder"]
    out_dir.mkdir(parents=True, exist_ok=True)
    prov_path = out_dir / "provenance.json"
    sheet_path = out_dir / "Candidates" / f"PREVIEW_{job['prefix']}_sheet.png"

    cands = sorted((out_dir / "Candidates").glob(f"{job['prefix']}_v*.npz")) if (out_dir / "Candidates").exists() else []
    if len(cands) >= num_variants and prov_path.exists() and sheet_path.exists():
        print(f"[SKIP] {job['folder']} already has {len(cands)} candidates & sheet.", flush=True)
        return {"folder": job["folder"], "status": "cached", "candidates": len(cands)}

    cmd = [
        sys.executable,
        str(CLIENT),
        "generate",
        "--engine", engine,
        "--prompt", job["prompt"],
        "--duration", str(job["duration"]),
        "--num-variants", str(num_variants),
        "--seed", str(job["seed"]),
        "--guidance-scale", str(job["guidance"]),
        "--prefix", job["prefix"],
        "--out-dir", str(out_dir),
        "--timeout-sec", "420",
    ]
    t0 = time.time()
    print(f"\n=== [{job['folder']}] {job['cn_name']} ({job['duration']}s x {num_variants}v, seed={job['seed']}) ===", flush=True)
    for attempt in (1, 2):
        res = subprocess.run(cmd, text=True)
        if res.returncode == 0:
            dt = time.time() - t0
            print(f"[OK] {job['folder']} completed in {dt:.1f}s", flush=True)
            return {"folder": job["folder"], "status": "ok", "elapsed_s": round(dt, 1)}
        print(f"[WARN] {job['folder']} attempt {attempt} failed (exit={res.returncode}), retrying in 5s...", flush=True)
        time.sleep(5.0)
    raise RuntimeError(f"Colab generation failed for {job['folder']}")


def collect_reviews_and_summary() -> Dict:
    REV_ROOT.mkdir(parents=True, exist_ok=True)
    summary = []
    for job in JOBS:
        out_dir = SRC_ROOT / job["folder"]
        pfx = job["prefix"]
        prov = json.loads((out_dir / "provenance.json").read_text(encoding="utf-8")) if (out_dir / "provenance.json").exists() else {}

        copied = {}
        for kind, src_name in (
            ("sheet_png", f"PREVIEW_{pfx}_sheet.png"),
            ("gif", f"PREVIEW_{pfx}.gif"),
            ("html_3d", f"PREVIEW_{pfx}_3d.html"),
        ):
            src_f = out_dir / "Candidates" / src_name
            if not src_f.exists():
                src_f = out_dir / src_name
            if src_f.exists():
                dst_f = REV_ROOT / src_name
                shutil.copy2(src_f, dst_f)
                copied[kind] = str(dst_f)

        summary.append({
            "folder": job["folder"],
            "prefix": pfx,
            "cn_name": job["cn_name"],
            "duration_s": job["duration"],
            "seed": job["seed"],
            "prompt": job["prompt"],
            "transport": prov.get("transport"),
            "engine": prov.get("engine"),
            "variants": prov.get("variants") or prov.get("candidates") or [],
            "previews": copied,
        })

    out_summary = {
        "monster": "ChainWatcher",
        "batch": "ColabMotion_20261216_Base5",
        "scope": "Base 5 states only (Idle/Walk/Chase/Hit/Death; attacks deferred)",
        "src_root": str(SRC_ROOT),
        "review_root": str(REV_ROOT),
        "jobs": summary,
    }
    (REV_ROOT / "colab_base5_summary.json").write_text(json.dumps(out_summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (SRC_ROOT / "colab_base5_summary.json").write_text(json.dumps(out_summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_summary


def main():
    SRC_ROOT.mkdir(parents=True, exist_ok=True)
    REV_ROOT.mkdir(parents=True, exist_ok=True)
    t_all = time.time()
    results = []
    for job in JOBS:
        results.append(run_job(job))
    summary = collect_reviews_and_summary()
    print(f"\n[DONE] All {len(JOBS)} ChainWatcher base motion groups generated in {time.time() - t_all:.1f}s!", flush=True)
    print(f"Summary: {REV_ROOT / 'colab_base5_summary.json'}", flush=True)
    for item in summary["jobs"]:
        print(f"  - {item['folder']}: sheet={item['previews'].get('sheet_png')}", flush=True)


if __name__ == "__main__":
    main()
