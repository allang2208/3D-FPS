"""Author ALL formal 《炼金手记》 V2 PBR Textures, 3K Engraved Parchment, 17 Renaissance Etchings,
11 V2 Potion Plates & 5 Crisp SVG Architectural Decor Plates.

Outputs -> F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Textures/:
  1. 3K Engraved Parchment (3072x2304 RGB, Vellum + Alchemical Astrolabe/Titration Border baked cleanly):
     - T_AlchemyManual_Paper.png
  2. 2K/1K PBR Bookbinding Maps (already verified via author_alchemy_cover_preview.py):
     - T_AlchemyManual_Cover_{BC,N,ORM}.png      (2048x2048 Deep Forest-Emerald Morocco Leather + 24K Gold Foil)
     - T_AlchemyManual_Brass_{BC,N,ORM}.png      (1024x1024 Hammered Burnished Alchemical Gold-Brass)
     - T_AlchemyManual_Leather_{BC,N,ORM}.png    (1024x1024 Deep Forest-Espresso Inner Calfskin)
     - T_AlchemyManual_PageEdges_{BC,N}.png      (1024x512  Deckled Vellum Page Edges)
     - T_AlchemyManual_Ribbon_{BC,N,ORM}.png     (2048x1308 Woven Silk Bookmarks: 目录 Crimson / 末页 Cobalt)
  3. 17 Hand-Drawn Renaissance Sepia Pen-and-Watercolor Etchings (RGBA lossless):
     - T_AlchIllust_crest.png (1024x1024)
     - T_AlchIllust_cauldron.png (768x768)
     - T_AlchIllust_alchemy_{pure_base_fluid,redvein_extract,bluemarrow_crystals,active_catalyst,compound_stabilizer,silverleaf_essence}.png (512x512)
     - T_AlchIllust_step_{pour,stir,grind,heat,cool,centrifuge,bottle}.png (512x512)
     - T_AlchIllust_{quill,mastery}.png (512x512)
  4. 11 V2 Engraved-Waistband Potion Hero Plates (512x1024 RGBA lossless):
     - T_AlchPotion_{hp_potion,hp_potion_medium,hp_potion_high,hp_potion_special,
                     mp_potion,mp_potion_medium,mp_potion_high,mp_potion_special,
                     stamina_elixir,purify_elixir,focus_elixir}.png
  5. 6 Transparent Vector Architectural Decor Plates (RGBA lossless, zero runtime SVG overhead):
     - T_AlchDecor_Alembic.png (256x256)
     - T_AlchDecor_Seal_{Emerald,Crimson,Cobalt}.png (128x128)
     - T_AlchDecor_Astrolabe_{HP,MP,Elixir}.png (1024x1024)
"""
from __future__ import annotations

import json
import shutil
import sys
from collections import deque
from pathlib import Path
from urllib.parse import quote

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alchemy_ornaments as orn
import author_alchemy_cover_preview as cover_mod

REPO_ROOT  = Path(r"D:/FPS3D/FPSGAME")
ICONS_DIR  = REPO_ROOT / "Content/ColdSteelData/Icons"
VELLUM_PNG = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-Engraved/Art/Vellum.png")
EDGE_EXE   = Path(r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")

BRAIN_DIR  = Path(r"C:/Users/allan/.gemini/antigravity/brain/ec2bdfdb-0435-4c44-8014-2e864f5a7c62")
SRC_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/AlchemyManual20261221")
RAW_DIR    = SRC_DIR / "RawIllustrations"
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/AlchemyManual20261221")
TEX_DIR    = PROD_DIR / "Textures"
TMP_HTML   = PROD_DIR / "RenderDecorHTML"
REV_DIR    = Path(r"F:/FPSGAMEData/ArtReviews/AlchemyManual20261221")

RAW_MAP = {
    "cover_emblem": BRAIN_DIR / "alchemy_cover_emblem_1797784575517.jpg",
    "title_crest":  BRAIN_DIR / "alchemy_title_crest_1797784532972.jpg",
    "reagents_t1":  BRAIN_DIR / "alchemy_reagents_t1_quad_1797784437122.jpg",
    "reagents_t2":  BRAIN_DIR / "alchemy_reagents_t2_quad_1797785280064.jpg",
    "steps_t1":     BRAIN_DIR / "alchemy_steps_t1_quad_1797784698427.jpg",
    "steps_t2":     BRAIN_DIR / "alchemy_steps_t2_quad_1797785328514.jpg",
}

POTION_IDS = [
    "hp_potion", "hp_potion_medium", "hp_potion_high", "hp_potion_special",
    "mp_potion", "mp_potion_medium", "mp_potion_high", "mp_potion_special",
    "stamina_elixir", "purify_elixir", "focus_elixir",
]

for d in (RAW_DIR, TEX_DIR, TMP_HTML, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


def file_url(p: Path) -> str:
    return "file:///" + quote(p.resolve().as_posix(), safe="/:")


def extract_etching_rgba(img: Image.Image, target_size: int, white_cut: float = 236.0, protect_interior: bool = True) -> Image.Image:
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    wpt = float(np.percentile(lum, 94))
    scale = 255.0 / max(202.0, min(252.0, wpt))
    rgb = np.clip(rgb * scale, 0, 255)
    lum2 = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    sat = np.max(rgb, axis=2) - np.min(rgb, axis=2)
    darkness = np.clip((248.0 - lum2) / max(1.0, 248.0 - 146.0), 0.0, 1.0)
    chroma = np.clip((sat - 9.0) / 36.0, 0.0, 1.0)
    ink_alpha = np.clip(np.maximum(darkness * 1.42, chroma * 1.18), 0.0, 1.0)
    ink_alpha = np.where((lum2 > white_cut) & (sat < 14.0), 0.0, ink_alpha)

    if protect_interior:
        h, w = lum2.shape
        ext = np.zeros((h, w), dtype=bool)
        passable = (lum2 > 228.0) & (sat < 18.0)
        q: deque[tuple[int, int]] = deque()
        for x in range(w):
            if passable[0, x] and not ext[0, x]:
                ext[0, x] = True; q.append((0, x))
            if passable[h - 1, x] and not ext[h - 1, x]:
                ext[h - 1, x] = True; q.append((h - 1, x))
        for y in range(h):
            if passable[y, 0] and not ext[y, 0]:
                ext[y, 0] = True; q.append((y, 0))
            if passable[y, w - 1] and not ext[y, w - 1]:
                ext[y, w - 1] = True; q.append((y, w - 1))
        while q:
            cy, cx = q.popleft()
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and passable[ny, nx] and not ext[ny, nx]:
                    ext[ny, nx] = True
                    q.append((ny, nx))
        ext_d = ext.copy()
        ext_d[1:, :] |= ext[:-1, :]
        ext_d[:-1, :] |= ext[1:, :]
        ext_d[:, 1:] |= ext[:, :-1]
        ext_d[:, :-1] |= ext[:, 1:]
        ink_alpha = np.where(~ext_d, np.maximum(ink_alpha, 0.90), ink_alpha)

    darken = np.clip((lum2 - 24.0) / 231.0, 0.0, 1.0)
    out_rgb = np.clip(rgb * (0.90 + 0.10 * darken[:, :, None]), 0, 255)

    mask = ink_alpha > 0.08
    ys_m, xs_m = np.where(mask)
    if len(xs_m) > 20:
        pad_x = max(6, int((xs_m.max() - xs_m.min()) * 0.04))
        pad_y = max(6, int((ys_m.max() - ys_m.min()) * 0.04))
        bx0 = max(0, int(xs_m.min()) - pad_x)
        by0 = max(0, int(ys_m.min()) - pad_y)
        bx1 = min(rgb.shape[1], int(xs_m.max()) + pad_x)
        by1 = min(rgb.shape[0], int(ys_m.max()) + pad_y)
        out_rgb = out_rgb[by0:by1, bx0:bx1]
        ink_alpha = ink_alpha[by0:by1, bx0:bx1]

    rgba = np.dstack([out_rgb, np.clip(ink_alpha * 255.0, 0, 255)]).astype(np.uint8)
    pil_rgba = Image.fromarray(rgba, mode="RGBA")
    cw, ch = pil_rgba.size
    s = (target_size * 0.95) / max(cw, ch)
    nw, nh = max(1, int(round(cw * s))), max(1, int(round(ch * s)))
    resized = pil_rgba.resize((nw, nh), Image.Resampling.LANCZOS)
    r_rgb = resized.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.0, percent=88, threshold=3))
    sharpened = Image.merge("RGBA", (*r_rgb.split(), resized.split()[3]))
    canvas = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
    canvas.paste(sharpened, ((target_size - nw) // 2, (target_size - nh) // 2))
    return canvas


def archive_raws() -> None:
    for key, src in RAW_MAP.items():
        dst = RAW_DIR / f"{key}.jpg"
        if src.exists():
            shutil.copy2(src, dst)
        elif not dst.exists():
            raise FileNotFoundError(f"Missing raw art source: {src}")


def build_etchings() -> dict[str, Path]:
    out: dict[str, Path] = {}
    crest = extract_etching_rgba(Image.open(RAW_DIR / "title_crest.jpg"), 1024, protect_interior=True)
    p = TEX_DIR / "T_AlchIllust_crest.png"
    crest.save(p, compress_level=3)
    out["T_AlchIllust_crest"] = p

    def split_quad(raw_name: str, specs: list[tuple[str, int, bool]]) -> None:
        sheet = Image.open(RAW_DIR / raw_name).convert("RGB")
        sw, sh = sheet.size
        mx, my = sw // 2, sh // 2
        boxes = [
            (10, 10, mx - 10, my - 10),
            (mx + 10, 10, sw - 10, my - 10),
            (10, my + 10, mx - 10, sh - 10),
            (mx + 10, my + 10, sw - 10, sh - 10),
        ]
        for (name, sz, prot), box in zip(specs, boxes):
            im = extract_etching_rgba(sheet.crop(box), sz, protect_interior=prot)
            dst = TEX_DIR / f"{name}.png"
            im.save(dst, compress_level=3)
            out[name] = dst

    split_quad("reagents_t1.jpg", [
        ("T_AlchIllust_alchemy_pure_base_fluid",     512, True),
        ("T_AlchIllust_alchemy_redvein_extract",     512, True),
        ("T_AlchIllust_alchemy_bluemarrow_crystals", 512, True),
        ("T_AlchIllust_cauldron",                    512, True),
    ])
    split_quad("reagents_t2.jpg", [
        ("T_AlchIllust_alchemy_active_catalyst",     512, True),
        ("T_AlchIllust_alchemy_compound_stabilizer", 512, True),
        ("T_AlchIllust_alchemy_silverleaf_essence",  512, True),
        ("T_AlchIllust_quill",                       512, True),
    ])
    split_quad("steps_t1.jpg", [
        ("T_AlchIllust_step_pour",   512, True),
        ("T_AlchIllust_step_stir",   512, False),
        ("T_AlchIllust_step_grind",  512, True),
        ("T_AlchIllust_step_bottle", 512, True),
    ])
    split_quad("steps_t2.jpg", [
        ("T_AlchIllust_step_heat",       512, True),
        ("T_AlchIllust_step_cool",       512, True),
        ("T_AlchIllust_step_centrifuge", 512, True),
        ("T_AlchIllust_mastery",         512, True),
    ])
    return out


def build_potion_plates() -> dict[str, Path]:
    out: dict[str, Path] = {}
    for pid in POTION_IDS:
        src = ICONS_DIR / f"{pid}.png"
        if not src.exists():
            raise FileNotFoundError(f"Missing formal V2 potion icon: {src}")
        im = Image.open(src).convert("RGBA")
        # Normalize to exact 512x1024 RGBA (power-of-two for UE TMGS_SHARPEN3 mipmaps!)
        if im.size != (512, 1024):
            im = im.resize((512, 1024), Image.Resampling.LANCZOS)
        name = f"T_AlchPotion_{pid}"
        dst = TEX_DIR / f"{name}.png"
        im.save(dst, compress_level=3)
        out[name] = dst
    return out


def build_paper_and_decor_plates() -> dict[str, Path]:
    from playwright.sync_api import sync_playwright

    out: dict[str, Path] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(EDGE_EXE), headless=True)

        # 1. 3K Engraved Parchment Spread (3072x2304 RGB)
        ctx_p = browser.new_context(viewport={"width": 2048, "height": 1536}, device_scale_factor=1.5)
        pg = ctx_p.new_page()
        paper_html = (
            '<!doctype html><html><head><meta charset="utf-8"><style>'
            'html,body{margin:0;padding:0;width:2048px;height:1536px;overflow:hidden;}'
            f'.spread{{position:relative;width:2048px;height:1536px;background:url("{file_url(VELLUM_PNG)}") center/100% 100% no-repeat;isolation:isolate;}}'
            '.frame{position:absolute;inset:0;mix-blend-mode:multiply;opacity:.94;}'
            f'</style></head><body><div class="spread">{orn.engraving_frame()}</div></body></html>'
        )
        hf = TMP_HTML / "paper.html"
        hf.write_text(paper_html, encoding="utf-8")
        pg.goto(file_url(hf), wait_until="networkidle")
        paper_path = TEX_DIR / "T_AlchemyManual_Paper.png"
        pg.screenshot(path=str(paper_path), full_page=False)
        # Convert to clean RGB (no alpha channel needed for opaque 3K paper)
        Image.open(paper_path).convert("RGB").save(paper_path, compress_level=3)
        out["T_AlchemyManual_Paper"] = paper_path
        ctx_p.close()

        # 2. Transparent Vector Architectural Decor Plates (power-of-two RGBA!)
        def render_svg_plate(name: str, svg_markup: str, w: int, h: int, opacity: float = 1.0) -> None:
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1.0)
            page = ctx.new_page()
            html = (
                '<!doctype html><html><head><meta charset="utf-8"><style>'
                f'html,body{{margin:0;padding:0;width:{w}px;height:{h}px;background:transparent;display:grid;place-items:center;overflow:hidden;}}'
                f'svg{{width:{w}px;height:{h}px;opacity:{opacity};}}'
                f'</style></head><body>{svg_markup}</body></html>'
            )
            f_html = TMP_HTML / f"{name}.html"
            f_html.write_text(html, encoding="utf-8")
            page.goto(file_url(f_html), wait_until="networkidle")
            dst = TEX_DIR / f"{name}.png"
            page.screenshot(path=str(dst), omit_background=True, full_page=False)
            out[name] = dst
            ctx.close()

        render_svg_plate("T_AlchDecor_Alembic", orn.alembic_emblem(), 256, 256, 0.94)
        render_svg_plate("T_AlchDecor_Seal_Emerald", orn.mini_seal(128, orn.EMERALD), 128, 128, 0.95)
        render_svg_plate("T_AlchDecor_Seal_Crimson", orn.mini_seal(128, orn.CRIMSON), 128, 128, 0.95)
        render_svg_plate("T_AlchDecor_Seal_Cobalt",  orn.mini_seal(128, orn.COBALT),  128, 128, 0.95)
        render_svg_plate("T_AlchDecor_Astrolabe_HP",     orn.astrolabe_backdrop(orn.CRIMSON, "vitality"), 1024, 1024, 0.56)
        render_svg_plate("T_AlchDecor_Astrolabe_MP",     orn.astrolabe_backdrop(orn.COBALT,  "mana"),     1024, 1024, 0.56)
        render_svg_plate("T_AlchDecor_Astrolabe_Elixir", orn.astrolabe_backdrop(orn.EMERALD, "vitality"), 1024, 1024, 0.56)
        render_svg_plate("T_AlchDecor_Separator",        orn.separator(orn.EMERALD), 1024, 32, 0.94)

        browser.close()
    return out


def build_etchings_qa_sheet(etchings: dict[str, Path]) -> Path:
    W, H = 2048, 1140
    sheet = Image.new("RGB", (W, H), (24, 22, 20))
    draw = ImageDraw.Draw(sheet)
    f_hdr = ImageFont.truetype(str(REPO_ROOT / "Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf"), 30)
    f_lbl = ImageFont.truetype(str(REPO_ROOT / "Content/UI/CookingManual/Fonts/LXGWWenKai-Regular.ttf"), 20)
    draw.text((32, 20), "《炼金手记》V2 全套 17 枚文艺复兴钢笔水彩插画终检板", font=f_hdr, fill=(238, 208, 138))

    items = [
        ("T_AlchIllust_crest", "卷首炼金公徽"),
        ("T_AlchIllust_cauldron", "炼药铜釜蒸馏"),
        ("T_AlchIllust_alchemy_pure_base_fluid", "高纯调配基液"),
        ("T_AlchIllust_alchemy_redvein_extract", "赤脉根萃取物"),
        ("T_AlchIllust_alchemy_bluemarrow_crystals", "蓝髓菌结晶"),
        ("T_AlchIllust_alchemy_active_catalyst", "活性催化晶"),
        ("T_AlchIllust_alchemy_compound_stabilizer", "复合稳定剂"),
        ("T_AlchIllust_alchemy_silverleaf_essence", "银叶花精华"),
        ("T_AlchIllust_step_pour", "工序·投料"),
        ("T_AlchIllust_step_stir", "工序·调和"),
        ("T_AlchIllust_step_grind", "工序·研磨"),
        ("T_AlchIllust_step_heat", "工序·温养"),
        ("T_AlchIllust_step_cool", "工序·风冷"),
        ("T_AlchIllust_step_centrifuge", "工序·离心"),
        ("T_AlchIllust_step_bottle", "装瓶与沙漏"),
        ("T_AlchIllust_quill", "林芷羽毛笔"),
        ("T_AlchIllust_mastery", "精制双倍印"),
    ]
    for idx, (k, lbl) in enumerate(items):
        col, row = idx % 6, idx // 6
        x = 32 + col * 334
        y = 76 + row * 348
        card = Image.new("RGB", (300, 300), (242, 230, 204))
        im = Image.open(etchings[k]).convert("RGBA").resize((280, 280), Image.Resampling.LANCZOS)
        card.paste(im, (10, 10), im)
        sheet.paste(card, (x, y))
        draw.rectangle((x, y, x + 300, y + 300), outline=(120, 96, 60), width=2)
        draw.text((x + 150, y + 318), lbl, font=f_lbl, fill=(224, 214, 196), anchor="mm")

    qa = REV_DIR / "ALCHEMY_MANUAL_V2_ALL_ETCHINGS_QA.png"
    sheet.save(qa, compress_level=3)
    return qa


def main() -> None:
    archive_raws()
    # Ensure all 2K/1K cover/brass/leather/edges/ribbon PBR maps exist & are current
    cover_mod.run_textures(RAW_DIR / "cover_emblem.jpg")
    manifest: dict[str, Path] = {}
    for p in sorted(TEX_DIR.glob("T_AlchemyManual_*.png")):
        manifest[p.stem] = p
    etchings = build_etchings()
    manifest.update(etchings)
    manifest.update(build_potion_plates())
    manifest.update(build_paper_and_decor_plates())
    qa = build_etchings_qa_sheet(etchings)

    rec = {
        "texture_count": len(manifest),
        "textures": {k: str(v) for k, v in sorted(manifest.items())},
        "etchings_qa": str(qa),
    }
    (PROD_DIR / "textures-manifest.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALCHEMY_MANUAL_ASSETS_OK count={len(manifest)} qa={qa}")


if __name__ == "__main__":
    main()
