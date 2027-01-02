"""Shared chalk-outline helpers for EquipmentBlueprint/armor_patterns.py.

The old bulk publisher predated the approved item meshes and deferred recipes.
The current five fabrics and equipment recipes live in Content/ColdSteelData.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

DATA_DIR = Path(__file__).resolve().parents[2] / "Content" / "ColdSteelData"


# ---------------------------------------------------------------------------
# 14 Authentic Garment Silhouette Chalk-Line Patterns (Normalized [0.0..1.0]^2)
# Drawn as bright luminous white dashed cutting lines on the stretched cloth mat.
# Closed polygon loops (last point connects back to first point cleanly!).
# ---------------------------------------------------------------------------
PATTERNS: dict[str, list[list[float]]] = {
    # 1. Short-sleeve T-shirt
    "shirt_tshirt": [
        [0.40, 0.12], [0.50, 0.17], [0.60, 0.12],
        [0.74, 0.16], [0.87, 0.32], [0.78, 0.44], [0.69, 0.37],
        [0.69, 0.86], [0.31, 0.86],
        [0.31, 0.37], [0.22, 0.44], [0.13, 0.32], [0.26, 0.16],
    ],
    # 2. Long-sleeve jacket / sweater / tactical shirt
    "jacket_long": [
        [0.41, 0.10], [0.50, 0.17], [0.59, 0.10],
        [0.72, 0.15], [0.89, 0.42], [0.92, 0.68], [0.81, 0.71], [0.72, 0.41],
        [0.68, 0.62], [0.70, 0.88], [0.52, 0.88], [0.50, 0.82], [0.48, 0.88], [0.30, 0.88],
        [0.32, 0.62], [0.28, 0.41], [0.19, 0.71], [0.08, 0.68], [0.11, 0.42], [0.28, 0.15],
    ],
    # 3. Kevlar / Tactical Vest (contoured SAPI shoulders + waist wings)
    "tactical_vest": [
        [0.34, 0.11], [0.42, 0.11], [0.44, 0.22], [0.56, 0.22], [0.58, 0.11], [0.66, 0.11],
        [0.72, 0.24], [0.71, 0.46], [0.84, 0.52], [0.84, 0.78], [0.72, 0.82], [0.68, 0.88],
        [0.32, 0.88], [0.28, 0.82], [0.16, 0.78], [0.16, 0.52], [0.29, 0.46], [0.28, 0.24],
    ],
    # 4. Mage Robe (high collar + wide flowing bell sleeves + flared skirt hem)
    "mage_robe": [
        [0.42, 0.08], [0.50, 0.15], [0.58, 0.08],
        [0.72, 0.14], [0.90, 0.40], [0.93, 0.64], [0.76, 0.62], [0.68, 0.39],
        [0.67, 0.55], [0.78, 0.91], [0.54, 0.91], [0.50, 0.72], [0.46, 0.91], [0.22, 0.91],
        [0.33, 0.55], [0.32, 0.39], [0.24, 0.62], [0.07, 0.64], [0.10, 0.40], [0.28, 0.14],
    ],
    # 5. Heavy Armor Cuirass / Chainmail / Templar Robe-Cuirass (pauldrons + chest + fauld tassets)
    "heavy_cuirass": [
        [0.39, 0.10], [0.50, 0.16], [0.61, 0.10],
        [0.78, 0.13], [0.89, 0.25], [0.84, 0.42], [0.72, 0.40],
        [0.68, 0.60], [0.77, 0.76], [0.73, 0.90], [0.56, 0.86], [0.50, 0.92], [0.44, 0.86], [0.27, 0.90], [0.23, 0.76],
        [0.32, 0.60], [0.28, 0.40], [0.16, 0.42], [0.11, 0.25], [0.22, 0.13],
    ],
    # 6. Full-length Trousers / Jeans / Tactical / Chainmail / Plate Legs
    "trousers": [
        [0.27, 0.10], [0.73, 0.10],
        [0.77, 0.28], [0.74, 0.58], [0.72, 0.90], [0.56, 0.90],
        [0.54, 0.56], [0.50, 0.40], [0.46, 0.56],
        [0.44, 0.90], [0.28, 0.90], [0.26, 0.58], [0.23, 0.28],
    ],
    # 7. Cropped 3/4 Capri Pants
    "capri": [
        [0.26, 0.14], [0.74, 0.14],
        [0.78, 0.34], [0.73, 0.76], [0.56, 0.76],
        [0.53, 0.48], [0.50, 0.41], [0.47, 0.48],
        [0.44, 0.76], [0.27, 0.76], [0.22, 0.34],
    ],
    # 8. Cap / Boonie Hat / Beret
    "hat_cap": [
        [0.22, 0.62], [0.24, 0.38], [0.34, 0.24], [0.50, 0.20], [0.66, 0.24], [0.76, 0.38],
        [0.80, 0.60], [0.90, 0.67], [0.85, 0.76], [0.64, 0.74], [0.36, 0.74], [0.16, 0.72],
    ],
    # 9. Wizard Pointed Hat / Ranger Feather Hat
    "hat_wizard": [
        [0.52, 0.08], [0.64, 0.26], [0.69, 0.56],
        [0.91, 0.68], [0.86, 0.79], [0.50, 0.84], [0.14, 0.79], [0.09, 0.68],
        [0.31, 0.56], [0.37, 0.30],
    ],
    # 10. Combat / Plate Helmet / Crown Helm
    "helmet_plate": [
        [0.50, 0.11], [0.68, 0.17], [0.78, 0.34], [0.81, 0.58], [0.75, 0.84],
        [0.60, 0.88], [0.55, 0.68], [0.50, 0.72], [0.45, 0.68], [0.40, 0.88],
        [0.25, 0.84], [0.19, 0.58], [0.22, 0.34], [0.32, 0.17],
    ],
    # 11. Five-Finger Glove / Armored Gauntlet
    "gloves": [
        [0.33, 0.90], [0.68, 0.90], [0.72, 0.62],
        [0.77, 0.34], [0.70, 0.32], [0.66, 0.48],
        [0.64, 0.16], [0.56, 0.15], [0.54, 0.44],
        [0.50, 0.12], [0.42, 0.14], [0.43, 0.45],
        [0.36, 0.20], [0.29, 0.24], [0.33, 0.52],
        [0.18, 0.46], [0.15, 0.55], [0.29, 0.68],
    ],
    # 12. Boots / Greave Boots / Sneakers (side elevation tailored pattern)
    "boots": [
        [0.26, 0.12], [0.52, 0.12],
        [0.54, 0.46], [0.64, 0.60], [0.84, 0.67], [0.88, 0.78], [0.82, 0.86],
        [0.48, 0.86], [0.42, 0.82], [0.38, 0.86], [0.22, 0.86], [0.20, 0.72], [0.24, 0.48],
    ],
    # 13. Tactical / Quiver / Combat / Arcane Belt (contoured belt w/ buckle & side pouches)
    "belt": [
        [0.08, 0.40], [0.24, 0.36], [0.26, 0.28], [0.38, 0.28], [0.40, 0.36],
        [0.44, 0.32], [0.56, 0.32], [0.60, 0.36], [0.62, 0.28], [0.74, 0.28], [0.76, 0.36], [0.92, 0.40],
        [0.92, 0.60], [0.76, 0.64], [0.74, 0.74], [0.62, 0.74], [0.60, 0.64],
        [0.56, 0.68], [0.44, 0.68], [0.40, 0.64], [0.38, 0.74], [0.26, 0.74], [0.24, 0.64], [0.08, 0.60],
    ],
    # 14. Backpack / Sling Bag / Heavy Expedition Pack
    "backpack": [
        [0.36, 0.12], [0.50, 0.09], [0.64, 0.12],
        [0.73, 0.22], [0.76, 0.42], [0.84, 0.46], [0.84, 0.78], [0.75, 0.82],
        [0.72, 0.90], [0.28, 0.90], [0.25, 0.82],
        [0.16, 0.78], [0.16, 0.46], [0.24, 0.42], [0.27, 0.22],
    ],
}


def _marching_squares_longest_loop(field: np.ndarray, level: float = 0.5) -> list[tuple[float, float]]:
    """Extract sub-pixel accurate longest closed contour from a 2D scalar field using Marching Squares."""
    h, w = field.shape
    # Edges on each cell (x, y) connecting corners (x,y)-(x+1,y)-(x+1,y+1)-(x,y+1)
    # Edge indices: 0=top, 1=right, 2=bottom, 3=left
    # Lookup table for segments (a, b) given 4-bit mask (bit0=TL, bit1=TR, bit2=BR, bit3=BL)
    table = {
        0: [], 15: [],
        1: [(3, 0)], 14: [(0, 3)],
        2: [(0, 1)], 13: [(1, 0)],
        3: [(3, 1)], 12: [(1, 3)],
        4: [(1, 2)], 11: [(2, 1)],
        5: [(3, 0), (1, 2)], 10: [(0, 1), (2, 3)],
        6: [(0, 2)], 9: [(2, 0)],
        7: [(3, 2)], 8: [(2, 3)],
    }

    def interp(v0: float, v1: float) -> float:
        d = v1 - v0
        return 0.5 if abs(d) < 1e-6 else max(0.0, min(1.0, (level - v0) / d))

    def edge_pt(x: int, y: int, e: int, tl: float, tr: float, br: float, bl: float) -> tuple[float, float]:
        if e == 0:
            return (x + interp(tl, tr), float(y))
        if e == 1:
            return (float(x + 1), y + interp(tr, br))
        if e == 2:
            return (x + interp(bl, br), float(y + 1))
        return (float(x), y + interp(tl, bl))

    def edge_key(x: int, y: int, e: int) -> tuple[int, int, int]:
        # Canonical undirected grid-edge key: (orient 0=horiz/1=vert, gx, gy)
        if e == 0:
            return (0, x, y)
        if e == 2:
            return (0, x, y + 1)
        if e == 3:
            return (1, x, y)
        return (1, x + 1, y)

    adj: dict[tuple[int, int, int], list[tuple[int, int, int]]] = {}
    pts: dict[tuple[int, int, int], tuple[float, float]] = {}

    for y in range(h - 1):
        row0 = field[y]
        row1 = field[y + 1]
        for x in range(w - 1):
            tl = float(row0[x])
            tr = float(row0[x + 1])
            br = float(row1[x + 1])
            bl = float(row1[x])
            mask = (1 if tl >= level else 0) | (2 if tr >= level else 0) | (4 if br >= level else 0) | (8 if bl >= level else 0)
            segs = table[mask]
            if not segs:
                continue
            for ea, eb in segs:
                ka = edge_key(x, y, ea)
                kb = edge_key(x, y, eb)
                if ka not in pts:
                    pts[ka] = edge_pt(x, y, ea, tl, tr, br, bl)
                if kb not in pts:
                    pts[kb] = edge_pt(x, y, eb, tl, tr, br, bl)
                adj.setdefault(ka, []).append(kb)
                adj.setdefault(kb, []).append(ka)

    visited: set[tuple[int, int, int]] = set()
    best_loop: list[tuple[float, float]] = []
    for start in list(adj.keys()):
        if start in visited:
            continue
        loop_keys = [start]
        visited.add(start)
        cur = start
        while True:
            nxt = None
            for cand in adj.get(cur, ()):
                if cand not in visited:
                    nxt = cand
                    break
            if nxt is None:
                break
            visited.add(nxt)
            loop_keys.append(nxt)
            cur = nxt
        if len(loop_keys) > len(best_loop):
            best_loop = [pts[k] for k in loop_keys]
    return best_loop


def _taubin_smooth_closed(poly: list[tuple[float, float]], iters: int = 3) -> list[tuple[float, float]]:
    """Volume-preserving Taubin smoothing for closed 2D polygons (zero shrinkage!)."""
    pts = list(poly)
    n = len(pts)
    if n < 6:
        return pts
    for _ in range(iters):
        for factor in (0.45, -0.46):
            nxt = []
            for i in range(n):
                px, py = pts[(i - 1) % n]
                cx, cy = pts[i]
                nx, ny = pts[(i + 1) % n]
                mx = 0.5 * (px + nx)
                my = 0.5 * (py + ny)
                nxt.append((cx + factor * (mx - cx), cy + factor * (my - cy)))
            pts = nxt
    return pts


def _rdp_open(pts: list[tuple[float, float]], eps: float) -> list[tuple[float, float]]:
    if len(pts) <= 2:
        return pts
    ax, ay = pts[0]
    bx, by = pts[-1]
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    max_d2 = -1.0
    idx = 0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        if denom < 1e-12:
            d2 = (px - ax) ** 2 + (py - ay) ** 2
        else:
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
            qx, qy = ax + t * dx, ay + t * dy
            d2 = (px - qx) ** 2 + (py - qy) ** 2
        if d2 > max_d2:
            max_d2 = d2
            idx = i
    if max_d2 > eps * eps:
        left = _rdp_open(pts[: idx + 1], eps)
        right = _rdp_open(pts[idx:], eps)
        return left[:-1] + right
    return [pts[0], pts[-1]]


def _simplify_closed(pts: list[tuple[float, float]], target_min: int = 34, target_max: int = 62) -> list[tuple[float, float]]:
    """Closed-loop RDP simplification adapting epsilon to hit tailor-grade 34..62 vertex budget."""
    n = len(pts)
    if n <= target_max:
        return pts
    # Split at farthest pair for seam-free closed RDP
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    i0 = max(range(n), key=lambda i: (pts[i][0] - cx) ** 2 + (pts[i][1] - cy) ** 2)
    i1 = max(range(n), key=lambda i: (pts[i][0] - pts[i0][0]) ** 2 + (pts[i][1] - pts[i0][1]) ** 2)
    if i0 > i1:
        i0, i1 = i1, i0
    half1 = pts[i0 : i1 + 1]
    half2 = pts[i1:] + pts[: i0 + 1]

    lo, hi = 0.0008, 0.035
    best = pts
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        s1 = _rdp_open(half1, mid)
        s2 = _rdp_open(half2, mid)
        cand = s1[:-1] + s2[:-1]
        best = cand
        if len(cand) > target_max:
            lo = mid
        elif len(cand) < target_min:
            hi = mid
        else:
            break
    return best


def extract_true_silhouette(item: dict) -> tuple[list[list[float]], list[float]] | None:
    """Extract 1:1 smooth garment silhouette polygon + exact normalized iconBox [x0, y0, w, h] from real icon alpha."""
    rel = item.get("ue_icon") or item.get("icon") or ""
    if not rel:
        return None
    img_path = DATA_DIR / rel
    if not img_path.exists():
        return None

    im = Image.open(img_path).convert("RGBA")
    orig_w, orig_h = im.size
    # Pad image with transparent border so silhouettes touching edges always close cleanly
    pad = max(12, int(round(max(orig_w, orig_h) * 0.06)))
    padded = Image.new("RGBA", (orig_w + pad * 2, orig_h + pad * 2), (0, 0, 0, 0))
    padded.paste(im, (pad, pad))

    # Work on normalized 256-max grid for uniform smoothing across 213..480px icons
    scale_work = 256.0 / float(max(padded.width, padded.height))
    work_w = max(32, int(round(padded.width * scale_work)))
    work_h = max(32, int(round(padded.height * scale_work)))
    alpha_img = padded.split()[3].resize((work_w, work_h), Image.Resampling.BILINEAR)
    # Mild blur + morphological fill removes 1px stray alpha specks and smooths pixel stair-steps
    alpha_blur = alpha_img.filter(ImageFilter.GaussianBlur(radius=1.35))
    field = np.asarray(alpha_blur, dtype=np.float32) / 255.0

    raw_loop = _marching_squares_longest_loop(field, level=0.28)
    if len(raw_loop) < 12:
        return None

    # Convert back to original unpadded image pixel coordinates
    px_loop = [(x / scale_work - pad, y / scale_work - pad) for (x, y) in raw_loop]
    px_loop = _taubin_smooth_closed(px_loop, iters=4)

    xs = [p[0] for p in px_loop]
    ys = [p[1] for p in px_loop]
    bx0, bx1 = min(xs), max(xs)
    by0, by1 = min(ys), max(ys)
    bw = max(1.0, bx1 - bx0)
    bh = max(1.0, by1 - by0)

    # Fit silhouette bbox cleanly into [0.10..0.90] preserving exact aspect ratio!
    target_span = 0.80
    s = target_span / max(bw, bh)
    ox = 0.5 - 0.5 * (bx0 + bx1) * s
    oy = 0.5 - 0.5 * (by0 + by1) * s

    norm_loop = [(ox + x * s, oy + y * s) for (x, y) in px_loop]
    simp = _simplify_closed(norm_loop, target_min=36, target_max=60)
    if len(simp) < 8:
        return None

    # Ensure clockwise orientation in screen Y-down space (signed area > 0)
    area2 = 0.0
    m = len(simp)
    for i in range(m):
        x0, y0 = simp[i]
        x1, y1 = simp[(i + 1) % m]
        area2 += x0 * y1 - x1 * y0
    if area2 < 0.0:
        simp.reverse()

    # Rotate vertex array so index 0 sits at natural top-center start point (collar/crown/waistband)
    min_y = min(p[1] for p in simp)
    start_idx = min(range(len(simp)), key=lambda i: (simp[i][1] - min_y) * 2.2 + abs(simp[i][0] - 0.5))
    simp = simp[start_idx:] + simp[:start_idx]

    outline = [[round(max(0.04, min(0.96, x)), 4), round(max(0.04, min(0.96, y)), 4)] for (x, y) in simp]
    icon_box = [round(ox, 4), round(oy, 4), round(orig_w * s, 4), round(orig_h * s, 4)]
    return outline, icon_box


def pick_pattern_and_recipe(item: dict) -> dict:
    iid = item["id"]
    name = item.get("name", iid)
    slot = item.get("equipSlot", "armor")
    aset = item.get("armorSet", "")
    price = float(item.get("price", 0) or 0)
    df = item.get("defense", {}) or {}
    base_def = float(df.get("base", 0) or 0) if isinstance(df, dict) else 0.0
    mdef = float(df.get("magicBase", 0) or 0) if isinstance(df, dict) else 0.0
    bag_cells = int(item.get("bagExtraCells", 0) or 0)

    # 1. Pick exact silhouette pattern
    if slot == "armor":
        if "charcoal" in iid:
            pat = "shirt_tshirt"
        elif "mage_robe" in iid:
            pat = "mage_robe"
        elif "kevlar" in iid:
            pat = "tactical_vest"
        elif aset in ("knight_plate", "arcane_templar") or "chainmail" in iid:
            pat = "heavy_cuirass"
        else:
            pat = "jacket_long"
    elif slot == "pants":
        pat = "capri" if "capri" in iid else "trousers"
    elif slot == "helmet":
        if "mage_hat" in iid or "feather_hat" in iid:
            pat = "hat_wizard"
        elif aset in ("knight_plate", "arcane_templar", "modern_tactical") or "armet" in iid:
            pat = "helmet_plate"
        else:
            pat = "hat_cap"
    elif slot == "gloves":
        pat = "gloves"
    elif slot == "boots":
        pat = "boots"
    elif slot == "belt":
        pat = "belt"
    elif slot == "backpack":
        pat = "backpack"
    else:
        pat = "jacket_long"

    # 2. Pick tier (1..4) -> difficulty, time, tolerance, and thematic base inputs
    # (+1 selected tailoring fabric bolt is added dynamically by TailoringSystem!)
    is_arcane = aset == "arcane_templar" or "mage" in iid or "arcane" in iid
    is_plate = aset in ("knight_plate", "arcane_templar") or "chainmail" in iid or "steel" in iid or "armet" in iid or "armored" in iid
    is_tactical = aset == "modern_tactical" or "st6" in iid or "tactical" in iid or "hardknuckle" in iid or "pathfinder" in iid or "farreach" in iid or "special_duty" in iid

    if aset in ("arcane_templar", "knight_plate") or bag_cells >= 72:
        tier = 4
        diff = "大师 · 礼甲重工"
        secs = 70
        tol = 0.014
    elif is_plate or aset == "modern_tactical" or bag_cells >= 36 or slot == "belt":
        tier = 3
        diff = "精通 · 精裁甲衬"
        secs = 65
        tol = 0.016
    elif is_arcane or is_tactical or base_def >= 10 or price >= 45:
        tier = 2
        diff = "进阶 · 复合廓形"
        secs = 60
        tol = 0.018
    else:
        tier = 1
        diff = "入门 · 基础直弧"
        secs = 55
        tol = 0.020

    # Base inputs (balanced by theme & slot; 1x chosen tailor_fabric_* is added at craft time!)
    slot_scale = 2 if slot in ("armor", "backpack") else 1
    inputs = []
    if aset == "arcane_templar":
        inputs = [
            {"item": "steelIngot", "count": 2 * slot_scale},
            {"item": "platinumIngot", "count": slot_scale},
            {"item": "alchemy_silverleaf_essence", "count": 1},
            {"item": "leather_t4", "count": 2},
        ]
    elif aset == "knight_plate":
        inputs = [
            {"item": "steelIngot", "count": 3 * slot_scale},
            {"item": "leather_t3", "count": 2},
            {"item": "search_resin_adhesive", "count": 1},
        ]
    elif "chainmail" in iid or "steel" in iid or "armet" in iid or "armored_boots" in iid:
        inputs = [
            {"item": "ironIngot", "count": 2 * slot_scale},
            {"item": "leather_t2", "count": slot_scale},
        ]
    elif "blue_mage" in iid:
        inputs = [
            {"item": "leather_t2", "count": slot_scale},
            {"item": "magic_dust", "count": 3 * slot_scale},
        ]
    elif aset == "modern_tactical":
        inputs = [
            {"item": "steelIngot", "count": slot_scale},
            {"item": "leather_t4", "count": slot_scale},
            {"item": "search_laminated_strip", "count": 1},
            {"item": "search_resin_adhesive", "count": 1},
        ]
    elif "st6" in iid or "hardknuckle" in iid:
        inputs = [
            {"item": "leather_t2", "count": slot_scale},
            {"item": "search_laminated_strip", "count": 1},
            {"item": "ironIngot", "count": 1},
        ]
    elif slot == "belt":
        if "arcane" in iid:
            inputs = [{"item": "leather_t3", "count": 2}, {"item": "magic_dust", "count": 4}, {"item": "alchemy_bluemarrow_crystals", "count": 1}]
        elif "tactical" in iid:
            inputs = [{"item": "leather_t3", "count": 2}, {"item": "steelIngot", "count": 1}, {"item": "search_laminated_strip", "count": 1}]
        elif "melee" in iid:
            inputs = [{"item": "leather_t2", "count": 2}, {"item": "steelIngot", "count": 2}]
        else:
            inputs = [{"item": "leather_t1", "count": 4}, {"item": "leather_t2", "count": 1}]
    elif slot == "backpack":
        if bag_cells >= 90:
            inputs = [{"item": "leather_t4", "count": 3}, {"item": "steelIngot", "count": 2}, {"item": "search_laminated_strip", "count": 2}, {"item": "search_resin_adhesive", "count": 2}]
        elif bag_cells >= 54:
            inputs = [{"item": "leather_t3", "count": 2}, {"item": "leather_t2", "count": 2}, {"item": "search_laminated_strip", "count": 2}, {"item": "search_resin_adhesive", "count": 1}]
        elif bag_cells >= 36:
            inputs = [{"item": "leather_t2", "count": 2}, {"item": "leather_t1", "count": 2}, {"item": "search_resin_adhesive", "count": 1}]
        else:
            inputs = [{"item": "leather_t1", "count": 2}, {"item": "wood", "count": 1}]
    elif "leather" in iid or "boots" in iid or "gloves" in iid:
        inputs = [{"item": "leather_t1", "count": 1 + slot_scale}, {"item": "leather_t2", "count": 1}]
    else:
        # Everyday / workwear / ranger fabric wearables
        inputs = [{"item": "leather_t1", "count": slot_scale + (1 if "feather" in iid else 0)}, {"item": "wood", "count": 1}]

    # For backpacks (def=0), record reinforced tailored lining base defense (scaled by tailoring quality!)
    lining_def = 0
    if slot == "backpack":
        lining_def = 4 if bag_cells <= 18 else (6 if bag_cells <= 36 else (8 if bag_cells <= 54 else (10 if bag_cells <= 72 else 12)))

    extracted = extract_true_silhouette(item)
    if extracted is not None:
        outline, icon_box = extracted
        pat_label = f"silhouette_{iid}"
    else:
        outline = PATTERNS[pat]
        icon_box = [0.08, 0.08, 0.84, 0.84]
        pat_label = pat

    return {
        "id": f"tailor_{iid}",
        "output": iid,
        "name": name,
        "slot": slot,
        "armorSet": aset,
        "setName": item.get("setName", ""),
        "difficulty": diff,
        "tier": tier,
        "timeSeconds": secs,
        "tolerance": tol,
        "liningDefense": 0,
        "patternType": pat_label,
        "iconBox": icon_box,
        "outline": outline,
        "inputs": inputs,
    }


def main():
    raise RuntimeError(
        "Legacy bulk tailoring publication is retired. Use Tools/Items/EquipmentBlueprint/"
        "armor_patterns.py for item-specific outlines and Tools/TailoringFabrics20261225 "
        "for current fabric assets."
    )


if __name__ == "__main__":
    main()
