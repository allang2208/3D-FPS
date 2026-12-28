"""Host Python post-processor for SulfurMine-R1 V3.3 UE 5.8 D3D12 QA renders:
  - Computes exact Night Lighting Overexposure Gate metrics (Luma > 240 <= 0.10%, Luma > 250 == 0.00%)
  - Composes 6-Pack Exterior/Road/Steam & 4-Pack Interior/Night review contact boards
  - Copies boards into Artifact directory if passed via CLI arg.
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/SulfurMine_R1/UE58_D3D12")


def compose_board(entries: list[tuple[str, str]], cols: int, out_path: Path):
    tw, th = 960, 540
    rows = int(math.ceil(len(entries) / float(cols)))
    pad = 14
    hdr = 34
    board = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + hdr) + (rows + 1) * pad), (18, 22, 28))
    draw = ImageDraw.Draw(board)
    for idx, (fname, title) in enumerate(entries):
        p = OUT_DIR / fname
        if not p.is_file():
            continue
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + hdr + pad)
        board.paste(im, (x, y + hdr))
        draw.rectangle([x, y, x + tw, y + hdr], fill=(28, 34, 44))
        draw.text((x + 12, y + 10), title, fill=(246, 226, 127))
    board.save(out_path)
    print(f"[SM-D3D12-BOARD] Composed -> {out_path}", flush=True)


def main():
    metrics = {}
    night_p = OUT_DIR / "10_Night_Lighting_Gate.png"
    if night_p.is_file():
        arr = np.asarray(Image.open(night_p).convert("RGB"), dtype=np.float32)
        luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
        metrics["night_luma_gt240_pct"] = round(float((luma > 240.0).mean() * 100.0), 4)
        metrics["night_luma_gt250_pct"] = round(float((luma > 250.0).mean() * 100.0), 4)
        metrics["night_mean_luma"] = round(float(luma.mean()), 2)
        metrics["night_max_luma"] = round(float(luma.max()), 2)
        print(f"[SM-D3D12-NIGHT] {json.dumps(metrics)}", flush=True)

    b1 = OUT_DIR / "UE58_SulfurMine_Exterior_Road_Steam_6Pack.png"
    b2 = OUT_DIR / "UE58_SulfurMine_Interior_And_Night_4Pack.png"
    b3 = OUT_DIR / "UE58_SulfurMine_V4_6Fixes_QA.png"
    b4 = OUT_DIR / "UE58_SulfurMine_V5_7Fixes_QA.png"
    compose_board([
        ("01_Aerial_Outpost_Overview.png",       "01 Aerial Outpost + Mantaflow Smoke/Steam"),
        ("02_SpurRoad_PCG_GateJunction.png",     "02 61m R48 Spur Road + RoadVerge-R58 PCG + Gate"),
        ("03_NonFlat_Ground_POM_Ruts_Close.png", "03 Non-Flat Ground + 6-Step POM + Ruts + Wagon"),
        ("04_Kiln_Fumarole_MantaflowSteam.png",  "04 Calcarone Kiln + Fumarole Mantaflow Plumes"),
        ("05_AcidPool_EmeraldWater_Mist.png",    "05 Geothermal Acid Pool + Crystals + Low Mist"),
        ("06_CrushingShed_OreCrib_Campfire.png", "06 Crushing Shed + Ore Crib + Campfire + Barracks"),
    ], cols=3, out_path=b1)

    n_lbl = (f"10 Night Lighting Gate (L>240={metrics.get('night_luma_gt240_pct', -1):.3f}%, "
             f"L>250={metrics.get('night_luma_gt250_pct', -1):.3f}%)")
    compose_board([
        ("07_Barracks_1F_DiningSpread_Hearth.png", "07 Barracks 1F Dining Spread + Live Hearth Fire"),
        ("08_Barracks_2F_StairsRailing_Win.png",   "08 Barracks 2F Shop Interactive Windows & Railings"),
        ("09_Barracks_2F_BunkBeds_Desk.png",       "09 Barracks 2F Curved-Rail Quilted Bunks + Assay Desk"),
        ("10_Night_Lighting_Gate.png",             n_lbl),
    ], cols=2, out_path=b2)

    compose_board([
        ("11_V4_EastFence_Extension.png",        "Fix 1: East Perimeter Fence Extended to Hill Bank"),
        ("12_V4_Kiln_Spout_Molten.png",          "Fix 2: Kiln Spout-Aligned Blast-Furnace Molten Pour"),
        ("13_V4_WestStairs_ClearTreads.png",     "Fix 3: West Stairs Clear Treads + +27.98deg Ramp"),
        ("14_V4_Condenser_Nozzles_Molten.png",   "Fix 4: Condenser Bolted Flanges + Hooded Spouts + Molten"),
        ("15_V4_Campfire_Lamp_Separated.png",    "Fix 5: Upgraded Global Campfire Ring + Relocated Lamp"),
        ("16_V4_Barracks2F_Assay_Win_Bunks.png", "Fix 6: 2F Interactive Shop Windows + Assay Scale/Ledger + Bunks"),
    ], cols=3, out_path=b3)

    compose_board([
        ("17_V5_EastFence_StepPosts_EndPillar.png", "V5-1: East Fence Step Posts + Closed End Pillar + Climb"),
        ("18_V5_PureSulfurRocks_NoCones.png",       "V5-2: Pure Volcanic Sulfur Rocks (0 Cones, T2 Mineable)"),
        ("07_Barracks_1F_DiningSpread_Hearth.png",  "V5-3: Barracks 1F Dining Seating+SAN & 1F->2F Rail Col"),
        ("13_V4_WestStairs_ClearTreads.png",        "V5-4: 1:1 Unscaled West Stairs (Zero Air Wall / Vault)"),
        ("19_V5_Perimeter_Seamless_Transition.png", "V5-5: Organic Jagged Perimeter + Seamless Forest Blend"),
        ("01_Aerial_Outpost_Overview.png",          "V5-6: Full Outpost Overview (Organic Edge & Acid Pool)"),
    ], cols=3, out_path=b4)

    b5 = OUT_DIR / "UE58_SulfurMine_V6_Ruined_6Pack.png"
    b6 = OUT_DIR / "UE58_SulfurMine_V6_Ruined_vs_Restored_Compare.png"
    compose_board([
        ("20_V6_Ruined_Aerial_Overview.png",            "V6-1 Ruined Aerial Outpost (Cold Dead Industrial Zone)"),
        ("21_V6_Ruined_CalcaroneKiln_Bridge.png",       "V6-2 Breached Calcarone Kiln + Collapsed Charge Bridge"),
        ("22_V6_Ruined_Barracks_Campfire_Wagon.png",    "V6-3 Ruined Barracks + Cold Campfire + Wrecked Wagon"),
        ("23_V6_Ruined_LoadingYard_Gate_Fence.png",     "V6-4 Ruined Loading Platform + Gate + Breached Fence"),
        ("24_V6_Ruined_CrushingShed_Debris.png",        "V6-5 Ruined Crushing Shed + Smashed Sulfur Debris Cribs"),
        ("25_V6_Ruined_UpperBench_Condenser_Rails.png", "V6-6 Ruined Condenser Pipes + Torn Rails + Derailed Carts"),
    ], cols=3, out_path=b5)

    compose_board([
        ("20_V6_Ruined_Aerial_Overview.png",            "RUINED (Default): Aerial Overview"),
        ("01_Aerial_Outpost_Overview.png",              "RESTORED (Preview=1): Aerial Overview"),
        ("21_V6_Ruined_CalcaroneKiln_Bridge.png",       "RUINED: Breached Kiln & Collapsed Bridge"),
        ("04_Kiln_Fumarole_MantaflowSteam.png",         "RESTORED: Active Kiln, Bridge & Steam"),
        ("23_V6_Ruined_LoadingYard_Gate_Fence.png",     "RUINED: Caved Platform, Wrecked Wagon & Fence"),
        ("03_NonFlat_Ground_POM_Ruts_Close.png",        "RESTORED: Intact Platform, Wagon & Fence"),
    ], cols=2, out_path=b6)

    (OUT_DIR / "d3d12_qa_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    if len(sys.argv) > 1:
        art_dir = Path(sys.argv[1])
        art_dir.mkdir(parents=True, exist_ok=True)
        for bp in (b1, b2, b3, b4, b5, b6):
            if bp.is_file():
                shutil.copy2(bp, art_dir / bp.name)
        cake_cmp = Path("F:/FPSGAMEData/ArtReviews/SulfurMine_R1/V6_SulfurCake_vs_GoldIngot_Compare.png")
        if cake_cmp.is_file():
            shutil.copy2(cake_cmp, art_dir / cake_cmp.name)
        print(f"[SM-D3D12-BOARD] Copied boards -> {art_dir}", flush=True)


if __name__ == "__main__":
    main()
