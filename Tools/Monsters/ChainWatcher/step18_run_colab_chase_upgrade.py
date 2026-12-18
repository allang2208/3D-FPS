"""Step 18: Generate Upgraded Predatory Giant Lantern-Chasing Candidates via Colab HY-Motion 1.0.

Replaces the stiff/clunky duck-walk Chase clip with 3 high-contrast predatory giant lantern-chase
archetypes (4 variants each = 12 raw candidates) crafted for HY-Motion 1.0 physical biomechanics:
  - A (cw_chase_stalk):    Beacon-raised predatory chase (right arm bent forward-out carrying heavy lantern ahead + driving left arm)
  - B (cw_chase_brute):    Explosive juggernaut full-stride sprint (long ground-covering push-off + heavy right arm trailing weight)
  - C (cw_chase_predator): Relentless forward-leaning hunter lope (steady hip-height carry + sweeping/reaching left arm)

Storage compliance (WORKFLOW.md §4.1):
  - Raw candidates / .npz / .bvh / provenance.json:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/ColabChaseUpgrade_20261218/<group>/
  - Curated review sheets / GIFs / summary:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/ColabChaseUpgrade_20261218/
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

CLIENT = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline\colab_motion_client.py")
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\ColabChaseUpgrade_20261218")
REV_ROOT = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\ColabChaseUpgrade_20261218")

JOBS: List[Dict] = [
    {
        "folder": "A_stalk_beacon",
        "prefix": "cw_chase_stalk",
        "cn_name": "方案 A · 提灯照路猛追（右臂前抬提灯 + 左臂猛摆大步疾奔）",
        "duration": 3.2,
        "seed": 2301,
        "guidance": 5.4,
        "prompt": (
            "A tall powerful person runs straight forward with long aggressive predatory strides, "
            "torso leaning forward and hips driving strongly. His right arm is held forward and slightly out "
            "to the right with elbow bent carrying a heavy lantern ahead at chest height, "
            "while his left arm pumps hard in rhythm."
        ),
    },
    {
        "folder": "B_brute_sprint",
        "prefix": "cw_chase_brute",
        "cn_name": "方案 B · 狂暴巨汉冲锋（爆发大跨步猛冲 + 右臂后曳重灯）",
        "duration": 3.2,
        "seed": 2401,
        "guidance": 5.4,
        "prompt": (
            "A large heavy person charges straight forward in a powerful athletic sprint with long "
            "ground-covering strides and strong knee drive, upper torso leaning forward aggressively. "
            "His right arm hangs down slightly out to the side carrying a heavy weight trailing behind the stride, "
            "while his left arm drives forward powerfully."
        ),
    },
    {
        "folder": "C_predator_lope",
        "prefix": "cw_chase_predator",
        "cn_name": "方案 C · 俯身猎手急追（连贯大步急迫逼近 + 左手前探抓猎）",
        "duration": 3.2,
        "seed": 2501,
        "guidance": 5.4,
        "prompt": (
            "A tall predatory person runs straight forward in smooth relentless long strides with strong push-off "
            "and forward-leaning torso, head locked steadily ahead. His right arm stays steady at hip height "
            "slightly forward and outward carrying a heavy hanging weight, while his left arm swings wide "
            "and reaches forward aggressively with each stride."
        ),
    },
]


def run_job(
    job: Dict,
    engine: str,
    num_variants: int,
    url: Optional[str],
    token: Optional[str],
    proxy: Optional[str],
    force: bool,
) -> Dict:
    out_dir = SRC_ROOT / job["folder"]
    out_dir.mkdir(parents=True, exist_ok=True)
    prov_path = out_dir / "provenance.json"
    sheet_path = out_dir / "Candidates" / f"PREVIEW_{job['prefix']}_sheet.png"

    cands = sorted((out_dir / "Candidates").glob(f"{job['prefix']}_v*.npz")) if (out_dir / "Candidates").exists() else []
    if not force and len(cands) >= num_variants and prov_path.exists() and sheet_path.exists():
        print(f"[SKIP] {job['folder']} already has {len(cands)} candidates.", flush=True)
        return {"folder": job["folder"], "status": "cached", "candidates": len(cands)}

    cmd = [sys.executable, str(CLIENT)]
    if url:
        cmd += ["--url", url]
    if token:
        cmd += ["--token", token]
    if proxy is not None:
        cmd += ["--proxy", proxy]
    cmd += [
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
    print(f"\n=== [{job['folder']}] {job['cn_name']} ({job['duration']}s x {num_variants}v, engine={engine}) ===", flush=True)
    for attempt in (1, 2):
        res = subprocess.run(cmd, text=True)
        if res.returncode == 0:
            dt = time.time() - t0
            print(f"[OK] {job['folder']} completed in {dt:.1f}s", flush=True)
            return {"folder": job["folder"], "status": "ok", "elapsed_s": round(dt, 1)}
        print(f"[WARN] {job['folder']} attempt {attempt} failed (exit={res.returncode}), retrying in 4s...", flush=True)
        time.sleep(4.0)
    raise RuntimeError(f"Colab generation failed for {job['folder']}")


def collect_reviews() -> Dict:
    REV_ROOT.mkdir(parents=True, exist_ok=True)
    summary = []
    for job in JOBS:
        out_dir = SRC_ROOT / job["folder"]
        pfx = job["prefix"]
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
            "prompt": job["prompt"],
            "previews": copied,
        })
    out_summary = {"monster": "ChainWatcher", "batch": "ColabChaseUpgrade_20261218", "jobs": summary}
    (REV_ROOT / "summary.json").write_text(json.dumps(out_summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="hymotion_lite", choices=["hymotion_1b", "hymotion_lite"])
    ap.add_argument("--num-variants", type=int, default=4)
    ap.add_argument("--url", default=None)
    ap.add_argument("--token", default=None)
    ap.add_argument("--proxy", default=None)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    SRC_ROOT.mkdir(parents=True, exist_ok=True)
    REV_ROOT.mkdir(parents=True, exist_ok=True)
    for job in JOBS:
        run_job(job, args.engine, args.num_variants, args.url, args.token, args.proxy, args.force)
    summary = collect_reviews()
    print("\n[DONE] All 3 Chase Upgrade archetypes generated!", flush=True)
    for item in summary["jobs"]:
        print(f"  - {item['folder']}: {item['previews']}", flush=True)


if __name__ == "__main__":
    main()
