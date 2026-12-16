"""Step 6: Batch-generate all 8 LanternHusk State-Machine Motion Groups via Colab HY-Motion 1.0-Lite.

Storage compliance (WORKFLOW.md §4.1):
  - Raw candidates / .npz / .bvh / provenance.json:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/ColabMotion_20261214/<group>/
  - Curated review sheets / GIFs / 3D HTML / summary JSON:
      F:/FPSGAMEData/ArtReviews/LanternHusk/ColabMotion_20261214/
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
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\ColabMotion_20261214")
REV_ROOT = Path(r"F:\FPSGAMEData\ArtReviews\LanternHusk\ColabMotion_20261214")

JOBS: List[Dict] = [
    {
        "folder": "01_idle",
        "prefix": "lh_idle",
        "cn_name": "01 待机（驼背张臂戒备）",
        "duration": 4.0,
        "seed": 101,
        "guidance": 5.2,
        "prompt": (
            "A hunched fighter stands with knees bent and upper back curved forward, "
            "holding both arms naturally spread outward to the left and right sides in a ready-to-attack stance, "
            "swaying slightly with slow heavy breathing while both feet stay planted firmly on the ground."
        ),
    },
    {
        "folder": "02_walk",
        "prefix": "lh_walk",
        "cn_name": "02 巡逻行走（驼背持武慢行）",
        "duration": 4.0,
        "seed": 201,
        "guidance": 5.2,
        "prompt": (
            "A hunched person with curved upper back and slightly bent knees walks forward steadily at a slow stalking pace, "
            "holding both arms slightly wide out to the left and right sides away from the torso, "
            "taking heavy rhythmic steps straight forward."
        ),
    },
    {
        "folder": "03_chase",
        "prefix": "lh_chase",
        "cn_name": "03 追击快步（驼背压低扑近）",
        "duration": 3.2,
        "seed": 301,
        "guidance": 5.2,
        "prompt": (
            "A hunched fighter leans the upper torso low and forward while jogging briskly straight ahead, "
            "carrying both arms spread wide and low to the left and right sides ready to strike, "
            "driving forward with powerful predatory strides."
        ),
    },
    {
        "folder": "04_atk1_left_axe",
        "prefix": "lh_atk1_left_axe",
        "cn_name": "04 攻击1·左手斧头大范围劈砍（物理）",
        "duration": 2.6,
        "seed": 401,
        "guidance": 5.4,
        "prompt": (
            "From a hunched ready stance with arms spread wide, a fighter coils the entire torso far back to the left "
            "raising the left arm high, then steps forward forcefully and swings the left arm in a massive wide diagonal "
            "downward axe chop with full-body rotation and follow-through before recovering to guard."
        ),
    },
    {
        "folder": "05_atk2_right_hook",
        "prefix": "lh_atk2_right_hook",
        "cn_name": "05 攻击2·右手修剪钩横向劈砍（物理）",
        "duration": 2.2,
        "seed": 501,
        "guidance": 5.4,
        "prompt": (
            "From a hunched ready stance with arms spread wide, a fighter pulls the right arm back to the right side, "
            "steps slightly forward and whips the right arm in a sharp horizontal forehand slash across chest height "
            "with medium torso twist and follow-through, then snaps back to ready guard."
        ),
    },
    {
        "folder": "06_atk3_arcane_orb",
        "prefix": "lh_atk3_arcane_orb",
        "cn_name": "06 攻击3·头部发射蓝色能量球（魔法+5s减速）",
        "duration": 2.8,
        "seed": 601,
        "guidance": 5.4,
        "prompt": (
            "From a hunched ready stance, a person plants both feet wide, throws both arms outward and backward "
            "while pulling the head and chest back to gather force, then violently thrusts the head and upper torso "
            "forward in a sharp recoil snap to launch a projectile from the head, then recovers."
        ),
    },
    {
        "folder": "07_hit",
        "prefix": "lh_hit",
        "cn_name": "07 受击硬直（后仰踉跄）",
        "duration": 1.8,
        "seed": 701,
        "guidance": 5.2,
        "prompt": (
            "From a hunched combat stance with arms out wide, a person is struck hard in the chest, "
            "snapping the head and upper torso backward while flinging both arms outward and taking one quick "
            "stagger step back, then regains balance into a hunched ready stance."
        ),
    },
    {
        "folder": "08_death",
        "prefix": "lh_death",
        "cn_name": "08 死亡倒地（失能颓塌）",
        "duration": 2.8,
        "seed": 801,
        "guidance": 5.2,
        "prompt": (
            "From a hunched stance with arms spread wide, a person jerks backward as strength drains out, "
            "drops the head heavily forward, collapses at the knees, falls limply onto the ground with both arms "
            "splayed wide, and lies completely motionless on the floor."
        ),
    },
]


def run_job(job: Dict, engine: str = "hymotion_lite", num_variants: int = 4) -> Dict:
    out_dir = SRC_ROOT / job["folder"]
    out_dir.mkdir(parents=True, exist_ok=True)
    prov_path = out_dir / "provenance.json"
    sheet_path = out_dir / f"PREVIEW_{job['prefix']}_sheet.png"

    # Skip cleanly if already generated with all 4 variants!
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


def collect_reviews_and_summary():
    REV_ROOT.mkdir(parents=True, exist_ok=True)
    summary = []
    for job in JOBS:
        out_dir = SRC_ROOT / job["folder"]
        pfx = job["prefix"]
        prov = json.loads((out_dir / "provenance.json").read_text(encoding="utf-8")) if (out_dir / "provenance.json").exists() else {}

        # Copy preview assets to ArtReviews for clean user inspection
        copied = {}
        for kind, src_name in (
            ("sheet", f"PREVIEW_{pfx}_sheet.png"),
            ("gif", f"PREVIEW_{pfx}.gif"),
            ("html", f"{pfx}_preview.html"),
        ):
            sp = out_dir / src_name
            if not sp.exists():
                sp = out_dir / "Candidates" / src_name
            if sp.exists():
                dst = REV_ROOT / src_name
                shutil.copy2(sp, dst)
                copied[kind] = str(dst)

        # Also check per-variant preview htmls if single combined html doesn't exist
        if "html" not in copied:
            htmls = sorted(out_dir.rglob("*.html"))
            if htmls:
                dst = REV_ROOT / htmls[0].name
                shutil.copy2(htmls[0], dst)
                copied["html"] = str(dst)

        metrics = prov.get("metrics") or prov.get("candidates") or []
        summary.append({
            "folder": job["folder"],
            "prefix": pfx,
            "cn_name": job["cn_name"],
            "duration": job["duration"],
            "seed": job["seed"],
            "prompt": job["prompt"],
            "review_files": copied,
            "provenance_keys": list(prov.keys()),
            "metrics": metrics,
        })

    sum_path = REV_ROOT / "colab_all8_summary.json"
    sum_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[SUMMARY] Wrote {sum_path}", flush=True)
    print("STEP6_COLAB_ALL8=PASS", flush=True)


def main():
    only = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    SRC_ROOT.mkdir(parents=True, exist_ok=True)
    REV_ROOT.mkdir(parents=True, exist_ok=True)
    for job in JOBS:
        if only and job["folder"] not in only and job["prefix"] not in only:
            continue
        run_job(job)
    collect_reviews_and_summary()


if __name__ == "__main__":
    main()
