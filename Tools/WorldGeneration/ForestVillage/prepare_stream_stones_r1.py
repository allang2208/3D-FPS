"""Add sparse harvestable stone outcrops (SM_LS_Rock_00A..03A_Stone) to RiverLakeLandscape PCG along the stream banks.

Reads canonical EastBridge-R1 RiverLakeLandscape PCG (10,094 instances, preserving 100% of existing
shoreline boulders, cobbles, pebbles, reeds, ferns, driftwood, alders, shrubs & East Bridge pruning),
and appends sparse, well-grounded harvestable stream-bank stones in two distinct size tiers:
  - Small/Medium tier (SpanXY ~125..154 cm -> yields 1 stone)
  - Large tier        (SpanXY ~178..224 cm -> yields 2 stone)

Strict clearances:
  - Stream only (X in [-288..+382] m, lake_weight < 0.18), dry accessible bank (shore_sdf in [1.2..4.8] m, depth <= 0.0 m)
  - Gentle walkable slope (<= 19 deg)
  - >= 13.5 m min spacing between harvestable stones ("不用太密集", ~58-68 stones along ~670 m stream)
  - >= 9.0 m clear of East Bridge deck/abutment & >= 5.5 m clear of East Bridge approach road
  - >= 3.0 m clear of existing RiverLake hero boulders, shelves, fallen logs & alder saplings
  - >= 3.2 m clear of existing Hills/Plains standing tree trunks

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/StreamStones-R1/
    Themes/RiverLakeLandscape/{theme.id, theme.json, reference-meshes.txt, planting.bin}
    stream_stones_manifest.json
    stream_stones_verify.png
"""
import json
import math
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

POINT = np.dtype([("x", "<f4"), ("y", "<f4"), ("yaw", "<f4"), ("size", "<f4"), ("slot", "<i4")])

RL_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1")
EB_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1")
PLAINS_STD = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/StandardThemes/PlainsLandscape-v1.0/PlainsLandscape")
OUT_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/StreamStones-R1")

STONE_MESHES = [
    ("/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_00A_Stone.SM_LS_Rock_00A_Stone", 283.0),
    ("/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_01A_Stone.SM_LS_Rock_01A_Stone", 284.0),
    ("/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_02A_Stone.SM_LS_Rock_02A_Stone", 288.0),
    ("/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_03A_Stone.SM_LS_Rock_03A_Stone", 294.0),
]

SEED = 2026121301
BRIDGE_X = 58.5
BRIDGE_Y = 575.0


def sample_scalar(arr, rl_x0, rl_y0, rl_w, rl_h, x_m, y_m) -> float:
    gx = max(0.0, min(rl_w - 1.001, x_m - rl_x0))
    gy = max(0.0, min(rl_h - 1.001, y_m - rl_y0))
    ix, iy = int(gx), int(gy)
    fx, fy = gx - ix, gy - iy
    v00 = float(arr[iy, ix])
    v10 = float(arr[iy, ix + 1])
    v01 = float(arr[iy + 1, ix])
    v11 = float(arr[iy + 1, ix + 1])
    return (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy


def build_stream_stones():
    fields = np.load(RL_SRC / "river_lake_fields.npz")
    rl_x0, rl_y0 = int(fields["rl_x0"]), int(fields["rl_y0"])
    rl_w, rl_h = int(fields["rl_w"]), int(fields["rl_h"])
    z_rl = fields["z_new_rl"]
    depth_m = fields["actual_depth_m"]
    shore_sdf = fields["actual_shore_sdf"]
    lake_w = fields["lake_weight"]
    is_wet = fields["is_wet"] > 0

    gy_z, gx_z = np.gradient(z_rl)
    slope_deg = np.degrees(np.arctan(np.hypot(gx_z, gy_z))).astype(np.float32)

    eb_rl_dir = EB_SRC / "Themes/RiverLakeLandscape"
    orig_rec = np.fromfile(eb_rl_dir / "planting.bin", POINT)
    ref_meshes = [
        ln.strip()
        for ln in (eb_rl_dir / "reference-meshes.txt").read_text(encoding="utf-8-sig").splitlines()
        if ln.strip()
    ]
    orig_meta = json.loads((eb_rl_dir / "theme.json").read_text(encoding="utf-8"))

    # Build obstacle KD-tree from existing RiverLake solid props (hero boulders, shelves, logs, alders, shrubs)
    solid_slots = set()
    for i, path in enumerate(ref_meshes):
        low = path.lower()
        if any(k in low for k in (
            "boulder", "rock_formation", "rock_shelf", "mossy_log", "driftwood", "alder", "planttype"
        )):
            solid_slots.add(16 + i)

    rl_solid_pts = np.column_stack((
        orig_rec["x"][np.isin(orig_rec["slot"], list(solid_slots))] * 0.01,
        orig_rec["y"][np.isin(orig_rec["slot"], list(solid_slots))] * 0.01,
    ))
    rl_solid_tree = cKDTree(rl_solid_pts) if len(rl_solid_pts) else None

    # Build standing tree KD-tree from Hills harvest-trees + Hills canopy + Plains trees
    tree_pts_list = []
    ht_path = EB_SRC / "Themes/HillsLandscape/harvest-trees.f32"
    if ht_path.is_file():
        ht = np.fromfile(ht_path, "<f4").reshape(-1, 3)
        tree_pts_list.append(ht[:, :2] * 0.01)
    hills_bin = EB_SRC / "Themes/HillsLandscape/planting.bin"
    if hills_bin.is_file():
        hb = np.fromfile(hills_bin, POINT)
        hm = hb["slot"] < 4
        if hm.any():
            tree_pts_list.append(np.column_stack((hb["x"][hm] * 0.01, hb["y"][hm] * 0.01)))
    plains_bin = PLAINS_STD / "planting.bin"
    if plains_bin.is_file():
        pb = np.fromfile(plains_bin, POINT)
        p_refs = [
            ln.strip()
            for ln in (PLAINS_STD / "reference-meshes.txt").read_text(encoding="utf-8-sig").splitlines()
            if ln.strip()
        ]
        p_tree_slots = [16 + i for i, m in enumerate(p_refs) if "/Trees/" in m or "Oak" in m or "Alder" in m or "Birch" in m or "Willow" in m]
        pm = np.isin(pb["slot"], p_tree_slots)
        if pm.any():
            tree_pts_list.append(np.column_stack((pb["x"][pm] * 0.01, pb["y"][pm] * 0.01)))
    tree_pts = np.vstack(tree_pts_list) if tree_pts_list else np.zeros((0, 2), dtype=np.float32)
    tree_kdtree = cKDTree(tree_pts) if len(tree_pts) else None

    # Append 4 harvestable stone meshes to reference-meshes.txt
    stone_slots = []
    for mpath, raw_span in STONE_MESHES:
        if mpath in ref_meshes:
            slot = 16 + ref_meshes.index(mpath)
        else:
            slot = 16 + len(ref_meshes)
            ref_meshes.append(mpath)
        stone_slots.append((slot, mpath, raw_span))

    # Candidate dry accessible stream bank belt (strictly stream, NOT lake!)
    yy_i, xx_i = np.mgrid[rl_y0:rl_y0 + rl_h, rl_x0:rl_x0 + rl_w]
    stream_mask = (
        (xx_i >= -285) & (xx_i <= 380)
        & (yy_i >= 460) & (yy_i <= 625)
        & (lake_w < 0.16)
        & (shore_sdf >= 1.25) & (shore_sdf <= 4.80)
        & (depth_m <= 0.0)
        & (slope_deg <= 19.0)
    )
    # Exclude East Bridge deck, abutments & road approach corridor cleanly
    bridge_excl = (np.abs(xx_i - BRIDGE_X) <= 10.5) & (np.abs(yy_i - BRIDGE_Y) <= 26.0)
    stream_mask &= ~bridge_excl

    cy, cx = np.where(stream_mask)
    rng = np.random.default_rng(SEED)

    placed = []  # list of dicts
    placed_xy = []

    def is_valid_site(x_m: float, y_m: float, min_stone_spacing: float) -> bool:
        if abs(x_m - BRIDGE_X) <= 10.5 and abs(y_m - BRIDGE_Y) <= 26.0:
            return False
        # Keep away from road approach corridor east/west of bridge (X around 50..67, Y 490..650)
        if abs(x_m - BRIDGE_X) <= 6.2 and 495.0 <= y_m <= 645.0:
            return False
        if sample_scalar(depth_m, rl_x0, rl_y0, rl_w, rl_h, x_m, y_m) > 0.0:
            return False
        sdf_v = sample_scalar(shore_sdf, rl_x0, rl_y0, rl_w, rl_h, x_m, y_m)
        if sdf_v < 1.15 or sdf_v > 5.2:
            return False
        if sample_scalar(slope_deg, rl_x0, rl_y0, rl_w, rl_h, x_m, y_m) > 19.5:
            return False
        # Verify 1.2 m neighborhood is dry (no submerged corners!)
        for dx, dy in ((1.2, 0.0), (-1.2, 0.0), (0.0, 1.2), (0.0, -1.2)):
            if sample_scalar(depth_m, rl_x0, rl_y0, rl_w, rl_h, x_m + dx, y_m + dy) > 0.02:
                return False
        # Spacing against already placed harvestable stones
        ms2 = min_stone_spacing * min_stone_spacing
        for ox, oy in placed_xy:
            if (x_m - ox) ** 2 + (y_m - oy) ** 2 < ms2:
                return False
        # Clear of existing RiverLake solid boulders/logs/alders
        if rl_solid_tree is not None and rl_solid_tree.query([x_m, y_m])[0] < 2.9:
            return False
        # Clear of Hills / Plains standing tree trunks
        if tree_kdtree is not None and tree_kdtree.query([x_m, y_m])[0] < 3.4:
            return False
        return True

    def add_stone(x_m: float, y_m: float, large: bool):
        shape_idx = int(rng.integers(0, len(stone_slots)))
        slot, mpath, raw_span = stone_slots[shape_idx]
        # Small/Medium tier: SpanXY 124..152 cm -> yields 1 stone (< 165 cm threshold)
        # Large tier:        SpanXY 178..218 cm -> yields 2 stone (>= 165 cm threshold)
        target_span_cm = float(rng.uniform(178.0, 218.0)) if large else float(rng.uniform(124.0, 152.0))
        scale = target_span_cm / raw_span
        yaw = float(rng.uniform(-180.0, 180.0))
        gz = sample_scalar(z_rl, rl_x0, rl_y0, rl_w, rl_h, x_m, y_m)
        placed.append({
            "x_m": round(x_m, 2),
            "y_m": round(y_m, 2),
            "z_m": round(gz, 2),
            "yaw": round(yaw, 1),
            "scale": round(scale, 4),
            "span_cm": round(target_span_cm, 1),
            "tier": "large" if large else "small",
            "expected_yield": 2 if large else 1,
            "shape": shape_idx,
            "slot": slot,
            "mesh": mpath,
        })
        placed_xy.append((x_m, y_m))

    # Pass 1: Prioritize gentle, natural sparse stones near the East Bridge (both west/village bank & east bank,
    # X in [-60..+180] m, spacing >= 14.5 m) so Quest 3 players encounter stones naturally right along the stream!
    near_idx = np.where((rl_x0 + cx >= -60) & (rl_x0 + cx <= 180))[0]
    rng.shuffle(near_idx)
    near_target = 22
    for idx in near_idx:
        if len(placed) >= near_target:
            break
        x_m = float(rl_x0 + cx[idx]) + float(rng.uniform(-0.35, 0.35))
        y_m = float(rl_y0 + cy[idx]) + float(rng.uniform(-0.35, 0.35))
        if not is_valid_site(x_m, y_m, 14.5):
            continue
        is_large = (len(placed) % 9) in (0, 2, 4, 7)  # ~44% large (2 stone), ~56% small (1 stone)
        add_stone(x_m, y_m, is_large)

    # Pass 2: Sparse coverage along the remaining full stream length (X in [-285..+380] m, spacing >= 16.5 m)
    all_idx = np.arange(len(cx))
    rng.shuffle(all_idx)
    total_target = 60
    for idx in all_idx:
        if len(placed) >= total_target:
            break
        x_m = float(rl_x0 + cx[idx]) + float(rng.uniform(-0.35, 0.35))
        y_m = float(rl_y0 + cy[idx]) + float(rng.uniform(-0.35, 0.35))
        if not is_valid_site(x_m, y_m, 16.5):
            continue
        is_large = (len(placed) % 9) in (1, 3, 6, 8)
        add_stone(x_m, y_m, is_large)

    # Merge new stream stone records onto canonical EastBridge RiverLake planting.bin
    new_arr = np.array(
        [(p["x_m"] * 100.0, p["y_m"] * 100.0, p["yaw"], p["scale"], p["slot"]) for p in placed],
        dtype=POINT,
    )
    merged = np.concatenate([orig_rec, new_arr])

    out_theme_dir = OUT_SRC / "Themes/RiverLakeLandscape"
    out_theme_dir.mkdir(parents=True, exist_ok=True)
    (out_theme_dir / "theme.id").write_text("RiverLakeLandscape\n", encoding="ascii")
    (out_theme_dir / "reference-meshes.txt").write_text("\n".join(ref_meshes) + "\n", encoding="utf-8")
    merged.tofile(out_theme_dir / "planting.bin")

    small_cnt = sum(1 for p in placed if p["tier"] == "small")
    large_cnt = sum(1 for p in placed if p["tier"] == "large")
    total_yield = sum(p["expected_yield"] for p in placed)
    near_bridge = [p for p in placed if abs(p["x_m"] - BRIDGE_X) <= 120.0]
    near_bridge_yield = sum(p["expected_yield"] for p in near_bridge)

    new_meta = dict(orig_meta)
    new_meta["total_instances"] = int(len(merged))
    new_meta["mesh_palette_count"] = len(ref_meshes)
    new_meta["counts_by_group"] = dict(orig_meta.get("counts_by_group", {}))
    new_meta["counts_by_group"]["Rocks_HarvestStreamStones"] = len(placed)
    new_meta["reference_meshes"] = ref_meshes
    (out_theme_dir / "theme.json").write_text(json.dumps(new_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    manifest = {
        "batch": "StreamStones-R1",
        "base_instances": int(len(orig_rec)),
        "added_stream_stones": len(placed),
        "merged_instances": int(len(merged)),
        "small_count_yield1": small_cnt,
        "large_count_yield2": large_cnt,
        "total_expected_stone_yield": total_yield,
        "near_east_bridge_count": len(near_bridge),
        "near_east_bridge_yield": near_bridge_yield,
        "stone_slots": [{"slot": s, "mesh": m, "raw_span_cm": r} for s, m, r in stone_slots],
        "stones": placed,
    }
    (OUT_SRC / "stream_stones_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Render diagnostic top-down overlay PNG
    view_h, view_w = rl_w, rl_h
    bg = np.full((view_h, view_w, 3), (26, 38, 24), dtype=np.uint8)
    wet_v = np.flipud(is_wet.T)
    bg[wet_v] = (32, 92, 148)
    im = Image.fromarray(bg)
    dr = ImageDraw.Draw(im)
    # Mark East Bridge
    bu = float(BRIDGE_Y - rl_y0)
    bv = float((rl_x0 + rl_w - 1) - BRIDGE_X)
    dr.rectangle((bu - 12, bv - 6, bu + 12, bv + 6), outline=(255, 220, 80), width=2)
    # Plot stream stones: cyan = small (1 stone), bright gold = large (2 stone)
    for p in placed:
        u = float(p["y_m"] - rl_y0)
        v = float((rl_x0 + rl_w - 1) - p["x_m"])
        col = (255, 210, 64) if p["tier"] == "large" else (110, 240, 255)
        r = 4 if p["tier"] == "large" else 3
        dr.ellipse((u - r, v - r, u + r, v + r), fill=col, outline=(18, 18, 18))
    dr.text((8, 8), f"StreamStones-R1: {len(placed)} stones (Small={small_cnt}x1, Large={large_cnt}x2, Yield={total_yield})", fill=(255, 255, 255))
    im.save(OUT_SRC / "stream_stones_verify.png")

    print(
        f"STREAM_STONES_PREP_OK: added={len(placed)} (small={small_cnt}, large={large_cnt}, "
        f"total_yield={total_yield}, near_bridge={len(near_bridge)}/yield={near_bridge_yield}) "
        f"merged={len(merged)}"
    )


if __name__ == "__main__":
    build_stream_stones()
