"""Headless UE 5.8 Slate GPU Multi-Resolution Visual QA for Unified Cold Steel Dialogue Overhaul.
Renders 6 live Slate frames (1920x1080 + 1280x720 PIE) across Dungeon Random Events & NPC Dialogue
over real quarry cavern lighting, and verifies zero button overflow (max_overflow_px <= 1.0).
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\DialogueOverhaul_Pass1")
BACKDROP = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineEvents_ForemanLedger_Pass1\01_Before_FPS_CrimsonPillarOn.png")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    backdrop_str = str(BACKDROP) if BACKDROP.is_file() else ""
    res_str = str(u.DungeonEventSystemTools.capture_dialogue_layout_qa(str(OUT_DIR), backdrop_str))
    print(f"[DIALOGUE-QA-JSON] {res_str}", flush=True)
    res = json.loads(res_str)
    (OUT_DIR / "layout_audit.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    # Also re-verify C++ attribute check + 1000-seed two-pool self-test for zero regression
    pool_str = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    print(f"[POOL-SELFTEST] {pool_str}", flush=True)
    pool_res = json.loads(pool_str)

    if not res.get("ok"):
        raise RuntimeError(f"Dialogue layout QA FAILED: {res_str}")
    if not pool_res.get("soft_bounds_ok") or not pool_res.get("pool_ok"):
        raise RuntimeError(f"Pool self-test FAILED: {pool_str}")
    print("[DIALOGUE-QA-OK] All 6 Slate GPU frames & zero-overflow audits PASSED!", flush=True)


if __name__ == "__main__":
    main()
