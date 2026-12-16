"""
Step 5: Generate CandleHusk Two-Handed Polearm Charge-Thrust Attack Candidates via Colab HY-Motion 1.0-Lite.

User Request:
  「去colab做双手握持冲刺戳刺攻击的动作」

Generates 2 complementary sets (8 total candidates) so the user can pick the best pacing & form in one round:
  - Set A (01_charge_thrust, 3.0s x 4): Heavy 3-stride sprint charge -> explosive two-handed spear lunge -> recovery
  - Set B (02_burst_lunge,   2.6s x 4): Snappy 2-step burst dash -> sharp explosive two-handed forward stab -> guard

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
        "folder": "01_charge_thrust",
        "prefix": "ch_charge_thrust",
        "cn_name": "A 组 · 重型三步加速冲刺双手戳刺（3.0s）",
        "duration": 3.0,
        "num_variants": 4,
        "seed": 901,
        "guidance": 5.4,
        # 53 words — pure physical choreography (< 60 words HY-Motion rule)
        "prompt": (
            "A hunched fighter holds a long polearm horizontally with both hands, "
            "right hand forward and left hand behind at waist height, "
            "charges straight forward with three rapid heavy strides, "
            "plants the front foot hard and violently thrusts both arms straight ahead "
            "in a deep two-handed spear lunge, then recovers back to guard."
        ),
    },
    {
        "folder": "02_burst_lunge",
        "prefix": "ch_burst_lunge",
        "cn_name": "B 组 · 迅猛两步突进双手爆发前刺（2.6s）",
        "duration": 2.6,
        "num_variants": 4,
        "seed": 951,
        "guidance": 5.5,
        # 51 words — pure physical choreography (< 60 words HY-Motion rule)
        "prompt": (
            "From a hunched stance gripping a long spear with both hands, "
            "right hand forward and left hand behind, "
            "a fighter bursts forward in two fast driving steps, "
            "leans low and drives both arms straight ahead in a sharp explosive "
            "two-handed thrusting stab, then recoils cleanly back into ready guard."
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
    print(f"\n=== [Colab] {job['cn_name']} (engine={engine}, seed={job['seed']}) ===", flush=True)
    t0 = time.time()
    for attempt in (1, 2):
        res = subprocess.run(cmd, text=True)
        if res.returncode == 0:
            dt = round(time.time() - t0, 1)
            print(f"[OK] {job['folder']} completed in {dt}s", flush=True)
            return {"folder": job["folder"], "status": "ok", "elapsed_s": dt}
        print(f"[WARN] {job['folder']} attempt {attempt} failed (exit={res.returncode}), retrying in 6s...", flush=True)
        time.sleep(6.0)
    raise RuntimeError(f"Colab motion generation failed for {job['folder']}")


def main() -> None:
    engine = sys.argv[1] if len(sys.argv) > 1 else "hymotion_lite"
    SRC_ROOT.mkdir(parents=True, exist_ok=True)
    REV_ROOT.mkdir(parents=True, exist_ok=True)

    summary = []
    for job in JOBS:
        status = run_job(job, engine)
        out_dir = SRC_ROOT / job["folder"]
        pfx = job["prefix"]
        copied = {}
        for kind, fname in (
            ("sheet", f"PREVIEW_{pfx}_sheet.png"),
            ("gif", f"PREVIEW_{pfx}.gif"),
            ("html", f"{pfx}_preview.html"),
        ):
            sp = out_dir / fname
            if not sp.exists():
                sp = out_dir / "Candidates" / fname
            if sp.exists():
                dst = REV_ROOT / fname
                shutil.copy2(sp, dst)
                copied[kind] = str(dst)
        if "html" not in copied:
            htmls = sorted(out_dir.rglob("*.html"))
            if htmls:
                dst = REV_ROOT / htmls[0].name
                shutil.copy2(htmls[0], dst)
                copied["html"] = str(dst)

        prov_p = out_dir / "provenance.json"
        prov = json.loads(prov_p.read_text(encoding="utf-8")) if prov_p.exists() else {}
        summary.append({
            "folder": job["folder"],
            "prefix": pfx,
            "cn_name": job["cn_name"],
            "duration": job["duration"],
            "seed": job["seed"],
            "prompt": job["prompt"],
            "status": status,
            "review_files": copied,
            "metrics": prov.get("metrics") or prov.get("candidates") or [],
        })

    sum_p = REV_ROOT / "colab_charge_thrust_summary.json"
    sum_p.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[OK] Saved review summary -> {sum_p}", flush=True)
    print("STEP5_COLAB_CHARGE_THRUST=PASS", flush=True)


if __name__ == "__main__":
    main()
