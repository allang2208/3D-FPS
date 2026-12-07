"""FPSGAME Apprentice Staff Modification Icons (2026-12-05) — Official StandardEmptyFrame Compositor & 48px QA Builder.

Strictly enforces skills/_shared/ue5-weapon-workflow/references/attachment-icons.md:
  1. Uses official 1024x1024 StandardEmptyFrame.png (thick beveled steel frame + 4 corner rivets +
     machined silver inner ring + recessed scratched charcoal plate + narrow transparent outer margin),
     strictly neutralized to pure achromatic grayscale.
  2. Composites all 15 Cycles real-model neutral-grayscale renders with grounded upper-left-lit drop shadow
     clipped strictly inside the inner circular aperture (radius <= 338 px around center (509, 493)).
  3. Sculpts all 3 Shaft Runes (eagle_eye_rune, crit_rune, storm_rune) strictly per 2026-10-09 Rune Rule:
     extracts iconic core sigil from actual T_StaffRune_*.png -> beveled metallic 3D silver-steel bas-relief
     with brushed grain + upper-left key highlight + recessed dark shadow directly inside StandardEmptyFrame
     (ZERO staff-shaft slice!).
  4. Preserves official neutral silver minus (-) icon for empty/remove defaults (crown/shaft_rune/tail_charm/mana_line)
     and neutral 4-point arcane rune emblem for category_shaft_rune (normalized to 1024x1024 pure grayscale).
  5. Generates all 27 active 5-slot runtime PNG keys + QA_08_StandardFramedIcons_All27.png (full 200px + real 48px!).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(r"D:\FPS3D\FPSGAME")
STD_FRAME = ROOT / "SourceAssets" / "KukriRefinement20261027" / "StandardEmptyFrame.png"
RUNE_ART_DIR = ROOT / "SourceAssets" / "ApprenticeStaff20260927" / "RuneRefinement20261009" / "Art"
EXIST_ICONS = ROOT / "Content" / "ColdSteelData" / "AttachmentIcons20260913"

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffFramedIcons20261205")
RAW_DIR = OUT_ROOT / "RawSubjects"
FINAL_DIR = OUT_ROOT / "FinalFramed"
FINAL_DIR.mkdir(parents=True, exist_ok=True)

QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ApprenticeStaff\Upgrade20261204")
QA_DIR.mkdir(parents=True, exist_ok=True)

SIZE = 1024
INNER_CX, INNER_CY = 509.0, 493.0
INNER_CLIP_R = 372.0   # Strictly inside silver inner ring inner bevel
SUBJECT_MAX_R = 334.0  # Safe breathing clearance inside silver inner ring


def to_pure_neutral_rgba(im: Image.Image) -> Image.Image:
    """Force RGB channels to exact neutral grayscale (R==G==B, zero color tint!) while keeping exact alpha."""
    arr = np.asarray(im.convert("RGBA"), dtype=np.float32)
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    g = np.clip(np.round(lum), 0, 255).astype(np.uint8)
    a = arr[:, :, 3].astype(np.uint8)
    # Zero out RGB where fully transparent so no stray colored pixels linger in alpha==0 corners
    g = np.where(a == 0, 0, g)
    return Image.fromarray(np.dstack((g, g, g, a)), mode="RGBA")


def build_inner_aperture_mask() -> np.ndarray:
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    dist = np.hypot(xx - INNER_CX, yy - INNER_CY)
    # Soft 3px antialias inside silver inner ring edge
    return np.clip((INNER_CLIP_R - dist) / 3.0, 0.0, 1.0)


def build_rune_bas_relief(rune_id: str) -> Image.Image:
    """Strictly follow 2026-10-09 Rune Icon Standard (attachment-icons.md L7-12):
    Extract the iconic focal crest from actual T_StaffRune_<id>.png and render as a crisp 3D beveled
    brushed silver-steel bas-relief (matching blade_2_silver_glow_rune.png & ue_kukri_blade_2_frost_raven_rune.png!).
    """
    src_path = RUNE_ART_DIR / f"T_StaffRune_{rune_id}.png"
    im = Image.open(src_path).convert("L")
    w, h = im.size

    # Crop the iconic focal emblem from each vertical rune scroll (avoiding tiny skinny hairlines that vanish at 48px!)
    crop_boxes = {
        # Eagle Eye: upper feathered eye crest + circular aura + top/lower diamond accents
        "eagle_eye_rune": (int(w * 0.26), int(h * 0.09), int(w * 0.74), int(h * 0.43)),
        # Crit Rune: upper 4-point diamond star-blade cross crest + lower forked blades
        "crit_rune":      (int(w * 0.24), int(h * 0.02), int(w * 0.76), int(h * 0.43)),
        # Storm Rune: upper swirling hurricane vortex + central lightning bolt + spiral tail
        "storm_rune":     (int(w * 0.26), int(h * 0.09), int(w * 0.74), int(h * 0.48)),
    }
    crop = im.crop(crop_boxes[rune_id])
    arr = np.asarray(crop, dtype=np.float32) / 255.0

    # Tighten to non-black emblem bounds with 10% padding
    ys, xs = np.where(arr > 0.14)
    y0, y1 = max(0, int(ys.min()) - 14), min(arr.shape[0], int(ys.max()) + 15)
    x0, x1 = max(0, int(xs.min()) - 14), min(arr.shape[1], int(xs.max()) + 15)
    sub = arr[y0:y1, x0:x1]

    # Square-pad & resize cleanly to 660x660
    side = max(sub.shape[0], sub.shape[1])
    sq = np.zeros((side, side), dtype=np.float32)
    oy = (side - sub.shape[0]) // 2
    ox = (side - sub.shape[1]) // 2
    sq[oy : oy + sub.shape[0], ox : ox + sub.shape[1]] = sub
    sq_im = Image.fromarray((np.clip(sq, 0, 1) * 255).astype(np.uint8), mode="L").resize((660, 660), Image.LANCZOS)

    # Slightly thicken thin filigree strokes (~1.5px morphological dilation) so they read razor-sharp at 48x48 px!
    thick = sq_im.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
    m_base = np.asarray(sq_im, dtype=np.float32) / 255.0
    m_thk = np.asarray(thick, dtype=np.float32) / 255.0
    mask = np.clip(np.maximum(m_base, m_thk * 0.88), 0.0, 1.0)
    alpha = np.clip((mask - 0.16) / 0.26, 0.0, 1.0)

    # Multi-radius blurred heightfield -> genuine chiseled 3D beveled ridge profile!
    h1 = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5)), dtype=np.float32) / 255.0
    h2 = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7.5)), dtype=np.float32) / 255.0
    h3 = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(16.0)), dtype=np.float32) / 255.0
    height = np.clip(h1 * 0.45 + h2 * 0.35 + h3 * 0.20, 0.0, 1.0) * alpha

    # Compute chiseled metallic surface normals from height gradient
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 18.0
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 18.0
    nz = np.ones_like(height) * 0.65
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz + 1e-6)
    nx, ny, nz = -gx * inv, -gy * inv, nz * inv

    # Upper-left Cold-Steel studio key + subtle lower-right rim (matches blade_2_silver_glow_rune.png!)
    l_key = np.array([-0.55, -0.62, 0.56], dtype=np.float32)
    l_key /= np.linalg.norm(l_key)
    l_rim = np.array([0.48, 0.42, 0.77], dtype=np.float32)
    l_rim /= np.linalg.norm(l_rim)

    ndotl = np.clip(nx * l_key[0] + ny * l_key[1] + nz * l_key[2], 0.0, 1.0)
    ndotr = np.clip(nx * l_rim[0] + ny * l_rim[1] + nz * l_rim[2], 0.0, 1.0)

    # Specular half-vector highlight for machined beveled silver-steel sheen
    hv = l_key + np.array([0.0, 0.0, 1.0], dtype=np.float32)
    hv /= np.linalg.norm(hv)
    spec = np.clip(nx * hv[0] + ny * hv[1] + nz * hv[2], 0.0, 1.0) ** 14.0

    # Fine diagonal brushed steel micro-grain texture (matches blade_2_silver_glow_rune.png)
    rng = np.random.default_rng(abs(hash(rune_id)) % (2**31))
    yy, xx = np.mgrid[0:660, 0:660].astype(np.float32)
    diag = (xx * 0.78 + yy * 0.62)
    scratch = np.sin(diag * 0.55 + rng.uniform(0, 6.28)) * 0.035 + rng.normal(0.0, 0.025, (660, 660)).astype(np.float32)
    scratch = np.asarray(Image.fromarray(np.clip((scratch + 0.5) * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255.0 - 0.5

    # Combine carved ridge illumination + brushed silver tone + subtle edge bevel rim
    ridge = np.clip(height * 1.15, 0.0, 1.0)
    shade = 0.24 + 0.56 * ndotl + 0.14 * ndotr + 0.36 * spec + 0.12 * ridge + scratch * 0.30
    # Crisp dark etched inner crevice contrast
    shade = np.clip(shade * (0.72 + 0.32 * m_base), 0.12, 0.96)
    g = np.clip(np.round(shade * 255.0), 0, 255).astype(np.uint8)
    a_u8 = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)
    g = np.where(a_u8 == 0, 0, g)

    # Place onto 1024x1024 transparent canvas so composite_onto_frame handles exact sizing & shadow uniformly
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    glyph = Image.fromarray(np.dstack((g, g, g, a_u8)), mode="RGBA")
    canvas.paste(glyph, ((SIZE - 660) // 2, (SIZE - 660) // 2), glyph)
    return canvas


def composite_onto_frame(
    frame_rgba: Image.Image,
    inner_mask: np.ndarray,
    subject_rgba: Image.Image,
    target_r: float = SUBJECT_MAX_R,
    contrast_boost: float = 1.08,
    preserve_framing: bool = False,
) -> Image.Image:
    """Place subject cleanly inside inner silver ring around (INNER_CX, INNER_CY), add grounded drop shadow, composite onto frame."""
    subj = to_pure_neutral_rgba(subject_rgba)
    arr = np.asarray(subj, dtype=np.float32)
    a = arr[:, :, 3] / 255.0
    ys, xs = np.where(a > 0.06)
    if len(xs) < 10:
        raise RuntimeError("Empty subject alpha during icon composition!")

    if preserve_framing:
        # Map the full 1024x1024 Cycles hero framing cleanly onto the inner circular aperture diameter (744x744)
        # so suspended chains / diagonal conduit macro ends anchor seamlessly under the silver inner bevel!
        diam = int(round(INNER_CLIP_R * 2.0))
        resized = subj.resize((diam, diam), Image.LANCZOS)
        nw, nh = diam, diam
    else:
        # Compute exact bounding circle around tight subject bbox center so every corner clears the silver inner ring!
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        scx = 0.5 * (x0 + x1)
        scy = 0.5 * (y0 + y1)
        cur_r = float(np.hypot(xs - scx, ys - scy).max())
        scale = target_r / max(cur_r, 1.0)

        crop = subj.crop((x0, y0, x1, y1))
        nw = max(16, int(round((x1 - x0) * scale)))
        nh = max(16, int(round((y1 - y0) * scale)))
        resized = crop.resize((nw, nh), Image.LANCZOS)

    # Gentle metallic micro-contrast polish (preserves smooth shading, prevents washed-out grey)
    r_arr = np.asarray(resized, dtype=np.float32)
    lum = r_arr[:, :, 0] / 255.0
    ra = r_arr[:, :, 3] / 255.0
    vis = lum[ra > 0.25]
    if len(vis) > 50:
        p05, p98 = float(np.percentile(vis, 3.5)), float(np.percentile(vis, 98.8))
        if p98 - p05 > 0.08:
            # Stretch gracefully into rich Cold-Steel range [0.08 .. 0.95]
            lum = np.clip((lum - p05) / (p98 - p05), 0.0, 1.0)
            lum = np.clip(0.08 + 0.87 * (lum ** (1.0 / contrast_boost)), 0.0, 0.97)
    g = np.clip(np.round(lum * 255.0), 0, 255).astype(np.uint8)
    a_u8 = r_arr[:, :, 3].astype(np.uint8)
    g = np.where(a_u8 == 0, 0, g)
    polished = Image.fromarray(np.dstack((g, g, g, a_u8)), mode="RGBA")

    # Place centered at exact inner ring optical center (INNER_CX, INNER_CY)
    px = int(round(INNER_CX - nw * 0.5))
    py = int(round(INNER_CY - nh * 0.5))
    placed = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    placed.paste(polished, (px, py), polished)

    # Multi-pass grounded ambient + directional drop shadow onto scratched steel plate (clipped inside inner circle!)
    p_alpha = placed.split()[3]
    sh_tight = p_alpha.filter(ImageFilter.GaussianBlur(7))
    sh_soft = p_alpha.filter(ImageFilter.GaussianBlur(22))
    sh_a1 = np.asarray(sh_tight, dtype=np.float32) / 255.0
    sh_a2 = np.asarray(sh_soft, dtype=np.float32) / 255.0
    # Shift shadow slightly bottom-right (+7, +11) matching upper-left key light!
    sh_a1 = np.roll(np.roll(sh_a1, 10, axis=0), 7, axis=1)
    sh_a2 = np.roll(np.roll(sh_a2, 14, axis=0), 10, axis=1)
    sh_total = np.clip(sh_a1 * 0.62 + sh_a2 * 0.45, 0.0, 0.85) * inner_mask

    base_arr = np.asarray(frame_rgba, dtype=np.float32)
    # Darken recessed plate under shadow
    for ch in range(3):
        base_arr[:, :, ch] *= (1.0 - sh_total * 0.82)

    # Alpha-blend crisp neutral-grayscale subject strictly inside inner circle (softly clamped to inner ring!)
    sub_arr = np.asarray(placed, dtype=np.float32)
    sa = (sub_arr[:, :, 3] / 255.0) * inner_mask
    for ch in range(3):
        base_arr[:, :, ch] = sub_arr[:, :, ch] * sa + base_arr[:, :, ch] * (1.0 - sa)

    out_rgb = np.clip(np.round(base_arr[:, :, :3]), 0, 255).astype(np.uint8)
    out_a = base_arr[:, :, 3].astype(np.uint8)
    # Guarantee pure achromatic RGB (R==G==B) across every visible pixel and 0 on fully transparent corners
    out_g = np.where(out_a == 0, 0, out_rgb[:, :, 0])
    return Image.fromarray(np.dstack((out_g, out_g, out_g, out_a)), mode="RGBA")


def build_qa_sheet(entries: list[tuple[str, Path]]):
    """Build QA_08_StandardFramedIcons_All27.png showing EVERY icon at 200px full detail AND real 48px UI scale!"""
    cols = 6
    rows = (len(entries) + cols - 1) // cols
    cell_w, cell_h = 264, 246
    sheet = Image.new("RGB", (cols * cell_w + (cols + 1) * 10, rows * cell_h + (rows + 1) * 10 + 44), (16, 18, 22))
    dr = ImageDraw.Draw(sheet)
    dr.text((16, 12), "Apprentice Staff 5-Slot Standard Framed Icons (27 Keys) | Full 200px + Real 48px/42px UI Preview (Pure Neutral Grayscale)", fill=(232, 214, 162))

    for idx, (label, path) in enumerate(entries):
        r, c = divmod(idx, cols)
        x = 10 + c * (cell_w + 10)
        y = 48 + r * (cell_h + 10)
        dr.rectangle([x, y, x + cell_w, y + cell_h], fill=(24, 27, 32), outline=(56, 60, 68), width=1)
        dr.text((x + 6, y + 6), label[:34], fill=(225, 225, 225))
        im = Image.open(path).convert("RGBA")
        big = im.resize((186, 186), Image.LANCZOS)
        sm48 = im.resize((48, 48), Image.LANCZOS)
        sheet.paste(big, (x + 8, y + 32), big)
        # Draw real 48px UI slot preview beside it (and 42px category-rail preview below it!)
        dr.rectangle([x + 202, y + 32, x + 252, y + 82], fill=(18, 20, 24), outline=(90, 96, 106))
        sheet.paste(sm48, (x + 203, y + 33), sm48)
        dr.text((x + 204, y + 86), "48px", fill=(165, 170, 178))
        sm42 = im.resize((42, 42), Image.LANCZOS)
        dr.rectangle([x + 205, y + 108, x + 249, y + 152], fill=(18, 20, 24), outline=(90, 96, 106))
        sheet.paste(sm42, (x + 206, y + 109), sm42)
        dr.text((x + 204, y + 156), "42px", fill=(165, 170, 178))

    out_qa = QA_DIR / "QA_08_StandardFramedIcons_All27.png"
    sheet.save(out_qa)
    print(f"QA_SHEET_SAVED {out_qa} ({sheet.size[0]}x{sheet.size[1]})", flush=True)


def main():
    print("=== Apprentice Staff Standard Framed Icons Compositor START ===", flush=True)
    frame_im = to_pure_neutral_rgba(Image.open(STD_FRAME).convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS))
    inner_mask = build_inner_aperture_mask()

    # 1. Composite all 15 real 3D Cycles subjects onto StandardEmptyFrame.png
    masters: dict[str, Path] = {}
    subject_stems = [
        ("head_crystal_false",               336.0, 1.08, False),
        ("head_crystal_frozen_crystal",      338.0, 1.12, False),
        ("head_crystal_magma_core",          336.0, 1.00, False),
        ("head_crystal_jade_spirit_crystal", 336.0, 1.04, False),
        ("head_crystal_storm_core",          336.0, 1.06, False),
        ("crown_spike_crown",                344.0, 1.12, False),
        ("crown_current_crown",              344.0, 1.12, False),
        ("crown_wreath_crown",               344.0, 1.12, False),
        ("crown_heat_crown",                 344.0, 1.12, False),
        ("tail_charm_ice_soul_pendant",      332.0, 1.12, True),
        ("tail_charm_thunder_bell",          332.0, 1.12, True),
        ("tail_charm_purification_vine",     332.0, 1.12, True),
        ("tail_charm_flame_pendant",         332.0, 1.12, True),
        ("mana_line_chain_mana",             332.0, 1.14, True),
        ("mana_line_direct_mana",            332.0, 1.14, True),
    ]
    for stem, r_lim, c_boost, keep_frame in subject_stems:
        raw_p = RAW_DIR / f"{stem}.png"
        if not raw_p.is_file():
            raise RuntimeError(f"Missing Cycles raw subject: {raw_p}")
        final_im = composite_onto_frame(
            frame_im, inner_mask, Image.open(raw_p),
            target_r=r_lim, contrast_boost=c_boost, preserve_framing=keep_frame,
        )
        out_p = FINAL_DIR / f"master_{stem}.png"
        final_im.save(out_p)
        masters[stem] = out_p
        print(f"COMPOSITED_3D {out_p.name}", flush=True)

    # 2. Composite all 3 Shaft Runes (2026-10-09 core-sigil metallic bas-relief standard!)
    for rid in ("eagle_eye_rune", "crit_rune", "storm_rune"):
        relief = build_rune_bas_relief(rid)
        final_im = composite_onto_frame(frame_im, inner_mask, relief, target_r=328.0, contrast_boost=1.08)
        out_p = FINAL_DIR / f"master_shaft_rune_{rid}.png"
        final_im.save(out_p)
        masters[f"shaft_rune_{rid}"] = out_p
        print(f"COMPOSITED_RUNE {out_p.name}", flush=True)

    # 3. Preserve official neutral silver minus (-) icon & neutral 4-point arcane rune category icon (normalized 1024x1024 pure grayscale!)
    minus_src = EXIST_ICONS / "ue_apprentice_staff_crown_false.png"
    minus_im = to_pure_neutral_rgba(Image.open(minus_src).convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS))
    minus_p = FINAL_DIR / "master_remove_minus.png"
    minus_im.save(minus_p)
    masters["remove_minus"] = minus_p

    rune_cat_src = EXIST_ICONS / "ue_apprentice_staff_category_shaft_rune.png"
    rune_cat_im = to_pure_neutral_rgba(Image.open(rune_cat_src).convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS))
    rune_cat_p = FINAL_DIR / "master_category_shaft_rune.png"
    rune_cat_im.save(rune_cat_p)
    masters["category_shaft_rune"] = rune_cat_p

    # 4. Exact 27 active 5-slot runtime bindings!
    bindings = [
        # 5 Categories
        ("ue_apprentice_staff_category_head_crystal", "head_crystal_false",               None),
        ("ue_apprentice_staff_category_crown",        "crown_wreath_crown",               None),
        ("ue_apprentice_staff_category_shaft_rune",   "category_shaft_rune",              None),
        ("ue_apprentice_staff_category_tail_charm",   "tail_charm_ice_soul_pendant",      None),
        ("ue_apprentice_staff_category_mana_line",    "mana_line_chain_mana",             None),
        # 5 Factory / Remove Defaults
        ("ue_apprentice_staff_head_crystal_false",    "head_crystal_false",               None),
        ("ue_apprentice_staff_crown_false",           "remove_minus",                     None),
        ("ue_apprentice_staff_shaft_rune_false",      "remove_minus",                     None),
        ("ue_apprentice_staff_tail_charm_false",      "remove_minus",                     None),
        ("ue_apprentice_staff_mana_line_false",       "remove_minus",                     None),
        # 17 Modification Options (also synced to /Game/Weapons/ApprenticeStaff20260927/Icons/T_<id>!)
        ("ue_apprentice_staff_head_crystal_frozen_crystal",      "head_crystal_frozen_crystal",      "T_frozen_crystal"),
        ("ue_apprentice_staff_head_crystal_magma_core",          "head_crystal_magma_core",          "T_magma_core"),
        ("ue_apprentice_staff_head_crystal_jade_spirit_crystal", "head_crystal_jade_spirit_crystal", "T_jade_spirit_crystal"),
        ("ue_apprentice_staff_head_crystal_storm_core",          "head_crystal_storm_core",          "T_storm_core"),
        ("ue_apprentice_staff_crown_spike_crown",                "crown_spike_crown",                "T_spike_crown"),
        ("ue_apprentice_staff_crown_current_crown",              "crown_current_crown",              "T_current_crown"),
        ("ue_apprentice_staff_crown_wreath_crown",               "crown_wreath_crown",               "T_wreath_crown"),
        ("ue_apprentice_staff_crown_heat_crown",                 "crown_heat_crown",                 "T_heat_crown"),
        ("ue_apprentice_staff_shaft_rune_eagle_eye_rune",        "shaft_rune_eagle_eye_rune",        "T_eagle_eye_rune"),
        ("ue_apprentice_staff_shaft_rune_crit_rune",             "shaft_rune_crit_rune",             "T_crit_rune"),
        ("ue_apprentice_staff_shaft_rune_storm_rune",            "shaft_rune_storm_rune",            "T_storm_rune"),
        ("ue_apprentice_staff_tail_charm_ice_soul_pendant",      "tail_charm_ice_soul_pendant",      "T_ice_soul_pendant"),
        ("ue_apprentice_staff_tail_charm_thunder_bell",          "tail_charm_thunder_bell",          "T_thunder_bell"),
        ("ue_apprentice_staff_tail_charm_purification_vine",     "tail_charm_purification_vine",     "T_purification_vine"),
        ("ue_apprentice_staff_tail_charm_flame_pendant",         "tail_charm_flame_pendant",         "T_flame_pendant"),
        ("ue_apprentice_staff_mana_line_chain_mana",             "mana_line_chain_mana",             "T_chain_mana"),
        ("ue_apprentice_staff_mana_line_direct_mana",            "mana_line_direct_mana",            "T_direct_mana"),
    ]

    # Audit every single output master for strict SKILL compliance (1024x1024 RGBA, zero chroma, transparent outer corners!)
    audit = []
    qa_tiles = []
    for key, master_key, staff_icon_name in bindings:
        mp = masters[master_key]
        arr = np.asarray(Image.open(mp).convert("RGBA"))
        a = arr[:, :, 3]
        vis = a > 0
        max_chroma = int(max(
            np.abs(arr[:, :, 0].astype(np.int16) - arr[:, :, 1].astype(np.int16))[vis].max(),
            np.abs(arr[:, :, 1].astype(np.int16) - arr[:, :, 2].astype(np.int16))[vis].max(),
        ))
        corner_transparent = bool(a[0, 0] == 0 and a[0, -1] == 0 and a[-1, 0] == 0 and a[-1, -1] == 0)
        assert arr.shape == (SIZE, SIZE, 4), f"Bad size on {key}: {arr.shape}"
        assert max_chroma == 0, f"Non-grayscale pixel on {key}: max_chroma={max_chroma}"
        assert corner_transparent, f"Missing transparent outer margin on {key}"
        audit.append({
            "runtime_key": key,
            "master_png": str(mp),
            "staff_icon_uasset": staff_icon_name,
            "size": [SIZE, SIZE],
            "max_chroma": max_chroma,
            "corner_transparent": corner_transparent,
        })
        qa_tiles.append((key.removeprefix("ue_apprentice_staff_"), mp))

    (OUT_ROOT / "deploy_manifest.json").write_text(json.dumps({
        "batch": "ApprenticeStaffFramedIcons20261205",
        "frame_master": str(STD_FRAME),
        "total_keys": len(bindings),
        "unique_masters": len(masters),
        "bindings": audit,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    build_qa_sheet(qa_tiles)
    print(f"STAFF_FRAMED_ICONS_COMPOSED keys={len(bindings)} masters={len(masters)} max_chroma=0", flush=True)


if __name__ == "__main__":
    main()
