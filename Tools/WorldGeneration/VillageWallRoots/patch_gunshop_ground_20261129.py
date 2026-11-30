"""Grade Gunshop (Plot 09 roadside) terrain cleanly in ForestVillageStreetRelief.inl & ForestVillageReliefData.inl.

Root cause:
  Gunshop was relocated to (-5100, 920, 4) cm (restored footprint X in [-5597..-4603], Y in [920..1832];
  ruined footprint X in [-5490..-4696], Y in [786..1961]) AFTER ForestVillageStreetRelief.inl and
  ForestVillageReliefData.inl were baked. As a result, live terrain rose to +32 cm on the west/rear half
  (intruding +28 cm above the +4 cm 1F floor) and plunged to -46 cm on the east half (floating the east wall).

Fix:
  1. Back up original .inl files with SHA-256 receipt to F:/FPSGAMEData/ArtProduction/VillageWallRoots/Pass20261129/Before/.
  2. Flatten Gunshop's full restored+ruined footprint + 1.45 m triangle lock collar + approach flagstone corridor
     to exact Z = 0.0 cm (cancelling live SettlementOffsets in L_ForestPathVillage.umap).
  3. Apply a smooth 4.0 m C2 quintic transition skirt + <= 8.0 cm/m slope limiter into Main Street, West Alley,
     Carpenter East Yard, and South Lane (leaving all other village plots 100% untouched).
"""
import hashlib
import json
import math
import re
import shutil
import struct
from pathlib import Path

import numpy as np

ROOT = Path(r"d:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\VillageWallRoots\Pass20261129")
BEFORE = PROD / "Before"
LIVE_OLD = ROOT / "Work/VillageWallRoots20261129/settlement_live.i16"

FVS_PATH = ROOT / "Source/FPSGAME/WorldGeneration/ForestVillageStreetRelief.inl"
FVR_PATH = ROOT / "Source/FPSGAME/WorldGeneration/ForestVillageReliefData.inl"
TVG_PATH = ROOT / "Source/FPSGAME/WorldGeneration/TemperateVillageGroundData.inl"

ROWS, COLS = 146, 119


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_inl_grid(path: Path) -> np.ndarray:
    txt = path.read_text(encoding="utf-8")
    rows = []
    for m in re.finditer(r"\{([-\d,\s]+)\}", txt):
        vals = [int(x) for x in re.findall(r"-?\d+", m.group(1))]
        if len(vals) == COLS:
            rows.append(vals)
    arr = np.array(rows, dtype=np.int32)
    assert arr.shape == (ROWS, COLS), f"Unexpected shape {arr.shape} in {path}"
    return arr


def parse_tvg_grid(path: Path) -> np.ndarray:
    txt = path.read_text(encoding="utf-8")
    raw = txt.split("Relief[Rows][Columns]={", 1)[1].split("};", 1)[0]
    vals = [int(x) for x in re.findall(r"-?\d+", raw)]
    arr = np.array(vals, dtype=np.float64).reshape(101, 131)
    return arr


def box_sd(x: np.ndarray, y: np.ndarray, cx: float, cy: float, hx: float, hy: float) -> np.ndarray:
    dx = np.maximum(np.abs(x - cx) - hx, 0.0)
    dy = np.maximum(np.abs(y - cy) - hy, 0.0)
    return np.hypot(dx, dy) + np.minimum(np.maximum(np.abs(x - cx) - hx, np.abs(y - cy) - hy), 0.0)


def quintic(t: np.ndarray) -> np.ndarray:
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def smooth_gunshop_zone(final_cm: np.ndarray, lx_m: np.ndarray, ly_m: np.ndarray, lock_mask: np.ndarray, active_mask: np.ndarray, max_grade: float = 8.0) -> np.ndarray:
    """Iterative C1/slope relaxation inside active_mask while keeping lock_mask == 0 and outside active_mask fixed."""
    z = final_cm.copy()
    z[lock_mask] = 0.0
    # Gentle Laplacian pre-smoothing in transition skirt only (not locked pad, not outside active zone)
    skirt = active_mask & (~lock_mask)
    for _ in range(18):
        avg = (
            np.roll(z, 1, axis=0) + np.roll(z, -1, axis=0) +
            np.roll(z, 1, axis=1) + np.roll(z, -1, axis=1)
        ) * 0.25
        z[skirt] = 0.65 * z[skirt] + 0.35 * avg[skirt]
    # Hard slope limiter against neighbors so no 1 m step exceeds max_grade cm/m
    for _ in range(40):
        changed = False
        for dy, dx, dist in ((0, 1, 1.0), (1, 0, 1.0), (1, 1, math.sqrt(2.0)), (1, -1, math.sqrt(2.0))):
            limit = max_grade * dist
            r0 = slice(0, ROWS - dy)
            r1 = slice(dy, ROWS)
            c0 = slice(max(0, -dx), COLS - max(0, dx))
            c1 = slice(max(0, dx), COLS - max(0, -dx))
            diff = z[r0, c0] - z[r1, c1]
            excess = np.abs(diff) - limit
            bad = excess > 0.05
            if not np.any(bad):
                continue
            ma = skirt[r0, c0] & bad
            mb = skirt[r1, c1] & bad
            both = ma & mb
            only_a = ma & (~mb)
            only_b = mb & (~ma)
            sgn = np.sign(diff)
            if np.any(both):
                z[r0, c0][both] -= 0.5 * sgn[both] * excess[both]
                z[r1, c1][both] += 0.5 * sgn[both] * excess[both]
                changed = True
            if np.any(only_a):
                z[r0, c0][only_a] -= sgn[only_a] * excess[only_a]
                changed = True
            if np.any(only_b):
                z[r1, c1][only_b] += sgn[only_b] * excess[only_b]
                changed = True
        z[lock_mask] = 0.0
        if not changed:
            break
    return z


def build_gunshop_field(x_m: np.ndarray, y_m: np.ndarray):
    # Union of restored walls (X in [-55.97..-46.03], Y in [9.20..18.32]) & ruined walls (X in [-54.90..-46.96], Y in [7.86..19.61])
    # Plus stepped stone plinth overhang (+0.20 m) and front doorway threshold (-51.0, 8.6)
    d_house = box_sd(x_m, y_m, -51.0, 13.75, 5.25, 6.05)
    # Approach flagstone walk (-51.0, Y in [2.3..8.8]) & front forecourt clearing (-51.0, Y in [2.2..8.5])
    d_flags = box_sd(x_m, y_m, -51.0, 5.55, 1.85, 3.25)
    d_court = box_sd(x_m, y_m, -51.0, 6.0, 4.0, 2.8)
    d_core = np.minimum(d_house, d_flags)
    # Full 1.45 m triangle collar locks ALL 3 vertices of any triangle touching house walls, plinths, or flagstones
    lock_mask = (d_core <= 1.45) | (d_court <= 0.60)
    # Smooth 4.4 m C2 quintic skirt outward (reaches west wall -60 m, Main Street Y=0, Carpenter yard -40 m, South Lane Y=23 m)
    d_blend = np.minimum(d_core, d_court + 0.85)
    weight = 1.0 - quintic((d_blend - 1.45) / 4.4)
    active_mask = d_blend < 6.8
    return lock_mask, weight, active_mask


def write_inl(path: Path, arr: np.ndarray, header_lines: list[str]):
    lines = list(header_lines)
    for row in arr.tolist():
        lines.append("    {" + ",".join(str(int(v)) for v in row) + "},")
    lines.append("};")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    BEFORE.mkdir(parents=True, exist_ok=True)
    before_hashes = {}
    for p in (FVS_PATH, FVR_PATH, TVG_PATH):
        dst = BEFORE / p.name
        if not dst.exists():
            shutil.copy2(p, dst)
        before_hashes[p.name] = sha256(dst)

    old_arr = np.array(struct.unpack(f"<{ROWS * COLS}h", LIVE_OLD.read_bytes()), dtype=np.float64).reshape(ROWS, COLS)
    fvs_old = parse_inl_grid(FVS_PATH).astype(np.float64)
    fvr_old = parse_inl_grid(FVR_PATH).astype(np.float64)
    tvg = parse_tvg_grid(TVG_PATH)

    j_idx, i_idx = np.indices((ROWS, COLS))
    lx_m = 71.0 - j_idx.astype(np.float64)
    ly_m = i_idx.astype(np.float64) - 59.0

    # Sample TVG at integer village-local knots
    tvg_at = np.zeros((ROWS, COLS), dtype=np.float64)
    inside_tvg = (np.abs(lx_m) < 65.0) & (np.abs(ly_m) < 50.0)
    tvg_at[inside_tvg] = tvg[(ly_m[inside_tvg] + 50.0).astype(int), (lx_m[inside_tvg] + 65.0).astype(int)]

    # Check Tavern + Gunshop before
    gun_in = (lx_m >= -56.0) & (lx_m <= -46.0) & (ly_m >= 9.0) & (ly_m <= 19.0)
    flags_in = (lx_m >= -52.0) & (lx_m <= -50.0) & (ly_m >= 2.0) & (ly_m <= 9.0)
    total_before = tvg_at + old_arr + fvs_old

    lock_mask, weight, active_mask = build_gunshop_field(lx_m, ly_m)

    # 1. Sited ForestVillageStreetRelief.inl: drive total_after = tvg_at + old_arr + fvs_new -> 0 on lock_mask
    blended_sited = total_before * (1.0 - weight)
    smoothed_sited = smooth_gunshop_zone(blended_sited, lx_m, ly_m, lock_mask, active_mask, max_grade=7.5)
    fvs_new = np.where(active_mask, np.rint(smoothed_sited - old_arr - tvg_at), fvs_old)
    assert np.max(np.abs(fvs_new)) <= 127, f"fvs_new exceeded int8: {fvs_new.min()}..{fvs_new.max()}"
    fvs_new_i8 = fvs_new.astype(np.int32)
    total_after = tvg_at + old_arr + fvs_new_i8

    # 2. Unsited ForestVillageReliefData.inl: drive fvr_new -> 0 on Gunshop lock_mask with same smooth skirt
    blended_unsited = fvr_old * (1.0 - weight)
    smoothed_unsited = smooth_gunshop_zone(blended_unsited, lx_m, ly_m, lock_mask, active_mask, max_grade=7.5)
    fvr_new = np.where(active_mask, np.rint(smoothed_unsited), fvr_old)
    assert np.max(np.abs(fvr_new)) <= 127, f"fvr_new exceeded int8: {fvr_new.min()}..{fvr_new.max()}"
    fvr_new_i8 = fvr_new.astype(np.int32)

    # Preserve exact headers of both .inl files
    fvs_header = FVS_PATH.read_text(encoding="utf-8").splitlines()[:2]
    fvr_lines = FVR_PATH.read_text(encoding="utf-8").splitlines()
    fvr_hdr_end = next(idx for idx, l in enumerate(fvr_lines) if "ReliefCm[Rows][Columns]" in l) + 1
    fvr_header = fvr_lines[:fvr_hdr_end]

    write_inl(FVS_PATH, fvs_new_i8, fvs_header)
    write_inl(FVR_PATH, fvr_new_i8, fvr_header)

    # Verify gradients in the modified zone
    gx = np.abs(np.diff(total_after, axis=0))
    gy = np.abs(np.diff(total_after, axis=1))
    zone_x = active_mask[:-1, :] | active_mask[1:, :]
    zone_y = active_mask[:, :-1] | active_mask[:, 1:]
    max_slope_after = float(max(gx[zone_x].max(), gy[zone_y].max()))

    # Verify zero regressions outside active_mask
    outside_diff = int(np.count_nonzero((fvs_new_i8 != fvs_old.astype(np.int32)) & (~active_mask)))

    receipt = {
        "batch": "VillageWallRoots/Pass20261129",
        "before_sha256": before_hashes,
        "after_sha256": {
            FVS_PATH.name: sha256(FVS_PATH),
            FVR_PATH.name: sha256(FVR_PATH),
        },
        "changed_knots_sited": int(np.count_nonzero(fvs_new_i8 != fvs_old.astype(np.int32))),
        "changed_knots_unsited": int(np.count_nonzero(fvr_new_i8 != fvr_old.astype(np.int32))),
        "outside_zone_regressions": outside_diff,
        "gunshop_interior_before_cm": [float(total_before[gun_in].min()), float(total_before[gun_in].max())],
        "gunshop_interior_after_cm": [float(total_after[gun_in].min()), float(total_after[gun_in].max())],
        "gunshop_flags_before_cm": [float(total_before[flags_in].min()), float(total_before[flags_in].max())],
        "gunshop_flags_after_cm": [float(total_after[flags_in].min()), float(total_after[flags_in].max())],
        "unsited_interior_before_cm": [float(fvr_old[gun_in].min()), float(fvr_old[gun_in].max())],
        "unsited_interior_after_cm": [float(fvr_new_i8[gun_in].min()), float(fvr_new_i8[gun_in].max())],
        "transition_max_slope_cm_per_m": round(max_slope_after, 2),
    }
    (PROD / "gunshop-ground-receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps(receipt, indent=2))

    # Print post-fix height map across Gunshop for visual verification
    print("\n=== POST-FIX GUNSHOP LIVE TERRAIN Z (cm; Gunshop floor = +4.0 cm) ===")
    print("ly\\lx  " + " ".join(f"{lx:5d}" for lx in range(-5900, -4299, 200)))
    for ly in range(400, 2201, 200):
        row_s = []
        for lx in range(-5900, -4299, 200):
            ii, jj = int(ly / 100 + 59), int(71 - lx / 100)
            row_s.append(f"{total_after[jj, ii]:+5.0f}")
        print(f"{ly:5d}: " + " ".join(row_s))


if __name__ == "__main__":
    main()
