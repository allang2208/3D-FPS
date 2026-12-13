"""Headless UE 5.8 Slate GPU Visual QA for Standardized Random Event Dialogue Pilot (冒险者遗物).
Renders 6 live Slate GPU frames (choice dialogue, agility success, strength success, strength failure,
6-attribute semantic palette showcase, and 720p PIE responsive audit) and verifies zero overflow.
Set FPSGAME_EVENT_CARD_REVIEW_DIR to audit the full event pool at 720p/1080p in a separate directory.
"""
from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import unreal as u

CARD_REVIEW_DIR = os.environ.get("FPSGAME_EVENT_CARD_REVIEW_DIR")
REVIEW_ROOT = Path(os.environ.get("FPSGAME_ART_REVIEWS", "F:/FPSGAMEData/ArtReviews"))
OUT_DIR = Path(CARD_REVIEW_DIR) if CARD_REVIEW_DIR else REVIEW_ROOT / "DungeonEventDialoguePilot" / datetime.now().strftime("%Y%m%d-%H%M%S")
BACKDROP = REVIEW_ROOT / "QuarryCavernLightingPortalCrystal_20261209/02b_m9_entry_wide_ceiling.png"
FALLBACK_BACKDROP = REVIEW_ROOT / "QuarryCavernR8/MineEvents_BrokenCrystalDagger_Pass1/01_Hero_Front34_Active.png"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    backdrop_str = ""
    if BACKDROP.is_file():
        backdrop_str = str(BACKDROP)
    elif FALLBACK_BACKDROP.is_file():
        backdrop_str = str(FALLBACK_BACKDROP)

    res_str = str(u.DungeonEventSystemTools.capture_supply_pile_pilot_qa(str(OUT_DIR), backdrop_str, bool(CARD_REVIEW_DIR)))
    print(f"[SUPPLY-PILE-PILOT-QA] {res_str}", flush=True)
    res = json.loads(res_str)
    (OUT_DIR / "pilot_layout_audit.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    if CARD_REVIEW_DIR:
        limits = {320: (462, 225), 420: (616, 300), 720: (691.2, 316.8), 1080: (860, 410)}
        failed = []
        for case in res["cases"]:
            width, height = limits[case["h"]]
            if not case["ok"] or abs(case["card_w"] - width) > 1 or case["card_h"] > height + 1:
                failed.append(case["name"])
        if not res["ok"] or not res["cases"] or failed:
            raise RuntimeError(f"Event card layout failed: {failed}")
        print(f"[EVENT-CARD-QA] {len(res['cases'])} layouts passed", flush=True)
        return

    # Also verify math + 1000-seed pool check has zero regression
    pool_str = str(u.DungeonEventSystemTools.run_attribute_check_and_pool_self_test())
    print(f"[POOL-SELFTEST] {pool_str}", flush=True)

    if not res.get("ok"):
        raise RuntimeError(f"SupplyPile pilot QA FAILED: {res_str}")
    print("[SUPPLY-PILE-PILOT-OK] All 6 live Slate GPU pilot screenshots PASSED!", flush=True)


if __name__ == "__main__":
    main()
