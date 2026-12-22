"""Run Direct3D-V3 Batch 3 (4 Workshop/Roadside Decorations) on Colab L4 safely.

- Submits each padded 1024x1024 hero input with `--queue` + `fetch` so Colab L4 picks up
  immediately even if Step 4 is still initializing, with automatic 1024 -> 512 fallback
  if L4 (22.5 GiB) hits OOM on 1024.
- Archives every job into `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/Direct3DOutputs/`
  and updates `manifest.json`.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

PY311  = r"C:\Users\allan\AppData\Local\Programs\Python\Python311\python.exe"
CWD    = Path(r"D:\FPS3D\FPSGAME")
CLIENT = CWD / "Tools" / "Direct3DPipeline" / "colab_direct3d_client.py"
IN_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\SteamWorkshop\Direct3DInputs")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\SteamWorkshop\Direct3DOutputs")

ITEMS = [
    ("SM_SW_AnvilOnOakStump",      "09_anvil_on_oak_stump_hero_pad1024.png",      202609),
    ("SM_SW_OilBarrelPallet",      "10_oil_barrel_pallet_hero_pad1024.png",       202610),
    ("SM_SW_SteamPipeValvePile",   "11_steam_pipe_valve_pile_hero_pad1024.png",   202611),
    ("SM_SW_OpenToolSupplyCrate",  "12_open_tool_supply_crate_hero_pad1024.png",  202612),
]


def run_cli(args: list[str]) -> tuple[int, str]:
    cmd = [PY311, "-B", str(CLIENT), *args]
    print(f"[CMD] {' '.join(cmd)}", flush=True)
    proc = subprocess.Popen(cmd, cwd=str(CWD), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    lines = []
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
        lines.append(line)
    rc = proc.wait()
    return rc, "".join(lines)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_p = OUT_DIR / "manifest.json"
    manifest = json.loads(manifest_p.read_text(encoding="utf-8")) if manifest_p.is_file() else {}
    if isinstance(manifest, list):
        manifest = {"legacy_batches": manifest}
    batch3 = manifest.setdefault("batch3_deco_l4", {})

    print("[BATCH3] Checking Colab Direct3D health...", flush=True)
    run_cli(["health"])

    active_res = 1024
    for name, fname, seed in ITEMS:
        if name in batch3 and (OUT_DIR / batch3[name]["job_id"] / "shape.glb").is_file():
            print(f"[SKIP] {name} already downloaded ({batch3[name]['job_id']})", flush=True)
            continue

        img_path = IN_DIR / fname
        if not img_path.is_file():
            raise FileNotFoundError(f"Missing input image: {img_path}")

        succeeded = False
        for attempt_res in ([active_res, 512] if active_res == 1024 else [512]):
            jid = None
            for q_try in range(1, 7):
                if q_try > 1:
                    wait_s = min(90, 25 * q_try)
                    print(f"[{name}] Drive rate-limit cooldown {wait_s}s before queue retry {q_try}/6...", flush=True)
                    time.sleep(wait_s)
                else:
                    time.sleep(12)
                print(f"\n=== [{name}] Submitting at resolution={attempt_res} max_tokens=80000 (try {q_try}) ===", flush=True)
                rc_q, out_q = run_cli([
                    "generate",
                    "--image", str(img_path),
                    "--resolution", str(attempt_res),
                    "--faces", "90000",
                    "--steps", "15",
                    "--max-tokens", "80000",
                    "--seed", str(seed),
                    "--background", "auto",
                    "--drive",
                    "--queue",
                    "--out", str(OUT_DIR),
                ])
                m = re.search(r"job_id\s*=\s*(mesh_[0-9_a-f]+|mv_[0-9_a-f]+)", out_q)
                if rc_q == 0 and m:
                    jid = m.group(1)
                    break
                if any(tok in out_q.lower() for tok in ("rate limited", "rate_limit", "429", "drive 或 https")):
                    continue
                raise RuntimeError(f"Queue failed for {name} (rc={rc_q}): {out_q[-400:]}")
            if not jid:
                raise RuntimeError(f"Queue exhausted retries for {name}")
            print(f"[{name}] Queued {jid}, waiting via fetch...", flush=True)

            rc_f, out_f = 1, ""
            for f_try in range(1, 6):
                if f_try > 1:
                    wait_s = min(90, 25 * f_try)
                    print(f"[{name}] Drive rate-limit cooldown {wait_s}s before fetch retry {f_try}/5 for {jid}...", flush=True)
                    time.sleep(wait_s)
                rc_f, out_f = run_cli(["fetch", jid, "--drive", "--out", str(OUT_DIR), "--timeout", "1800"])
                if rc_f == 0 and (OUT_DIR / jid / "shape.glb").is_file():
                    break
                if any(tok in out_f.lower() for tok in ("rate limited", "rate_limit", "429", "drive 或 https", "等待超时")):
                    continue
                break

            if rc_f == 0 and (OUT_DIR / jid / "shape.glb").is_file():
                meta = json.loads((OUT_DIR / jid / "job.json").read_text(encoding="utf-8"))
                batch3[name] = {
                    "job_id": jid,
                    "input": str(img_path),
                    "resolution": meta.get("resolution", attempt_res),
                    "triangles": meta.get("triangles"),
                    "peak_vram_gib": meta.get("peak_vram_gib"),
                    "elapsed": meta.get("elapsed"),
                    "shape_glb": str(OUT_DIR / jid / "shape.glb"),
                }
                manifest_p.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                active_res = attempt_res
                print(f"[DONE] {name} -> {jid} (res={attempt_res}, tris={meta.get('triangles')}, peak_vram={meta.get('peak_vram_gib')} GiB, elapsed={meta.get('elapsed')}s)", flush=True)
                succeeded = True
                break

            low = out_f.lower()
            if attempt_res == 1024 and ("显存不足" in out_f or "out of memory" in low or "cuda error" in low):
                print(f"[FALLBACK] {name} hit OOM at 1024 on L4! Switching Batch 3 to 512 and retrying...", flush=True)
                active_res = 512
                continue
            raise RuntimeError(f"Fetch failed for {name} ({jid}, rc={rc_f}): {out_f[-500:]}")

        if not succeeded:
            raise RuntimeError(f"Failed generating {name}")

    print("\nBATCH3_DIRECT3D_ALL_4_DONE", flush=True)


if __name__ == "__main__":
    main()
