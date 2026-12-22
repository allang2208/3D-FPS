"""Process 3 new Outpost Upgrade track icons (256x256 RGBA PNG):
  - lumber_sawmill.png       (锯木加工)
  - observatory_scrolls.png  (卷轴研究与构造)
  - hunterlodge_resin.png    (树脂采集)

Dual-drive storage contract (WORKFLOW.md 4.1):
  - Script:         D:/FPS3D/FPSGAME/Tools/OutpostUpgrades/build_outpost_overhaul_icons_20261220.py
  - Editable raw:   F:/FPSGAMEData/ArtProduction/SourceAssets/UI/OutpostUpgrades20261220/
  - Formal output:  D:/FPS3D/FPSGAME/Content/ColdSteelUI/OutpostUpgrades/ (junction -> F:/FPSGAMEData/Content/...)
  - Review sheet:   F:/FPSGAMEData/ArtReviews/OutpostUpgrades/OutpostUpgrades20261220/
"""
from collections import deque
from pathlib import Path
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RAW_INPUTS = {
    "lumber_sawmill.png": (
        Path(r"C:/Users/allan/.gemini/antigravity/brain/ec2bdfdb-0435-4c44-8014-2e864f5a7c62/lumber_sawmill_raw_1797735404147.jpg"),
        True,
        120,
    ),
    "observatory_scrolls.png": (
        Path(r"C:/Users/allan/.gemini/antigravity/brain/ec2bdfdb-0435-4c44-8014-2e864f5a7c62/observatory_scrolls_raw_1797735414198.jpg"),
        True,
        60,
    ),
    "hunterlodge_resin.png": (
        Path(r"C:/Users/allan/.gemini/antigravity/brain/ec2bdfdb-0435-4c44-8014-2e864f5a7c62/hunterlodge_resin_raw_1797735428626.jpg"),
        False,
        200,
    ),
}

OUT_UI = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelUI/OutpostUpgrades")
SRC_ARCHIVE = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/OutpostUpgrades20261220")
QA_DIR = Path(r"F:/FPSGAMEData/ArtReviews/OutpostUpgrades/OutpostUpgrades20261220")

SRC_ARCHIVE.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)


def extract_rgba_icon(src_path: Path, out_name: str, cut_interior_white: bool, min_hole_px: int):
    archived = SRC_ARCHIVE / f"{Path(out_name).stem}_raw.jpg"
    if src_path.is_file():
        shutil.copy2(src_path, archived)
    elif not archived.is_file():
        raise FileNotFoundError(f"Missing raw icon source: {src_path}")

    im = Image.open(archived).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    h, w, _ = arr.shape

    dist = np.sqrt(np.mean((255.0 - arr) ** 2, axis=2))
    chroma = np.max(arr, axis=2) - np.min(arr, axis=2)
    min_c = np.min(arr, axis=2)

    bg_mask = np.zeros((h, w), dtype=bool)
    q = deque()
    seed_thresh = 26.0
    for x in range(w):
        for y in (0, h - 1):
            if dist[y, x] < seed_thresh and chroma[y, x] < 22.0 and not bg_mask[y, x]:
                bg_mask[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if dist[y, x] < seed_thresh and chroma[y, x] < 22.0 and not bg_mask[y, x]:
                bg_mask[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg_mask[ny, nx]:
                if dist[ny, nx] < 24.0 and chroma[ny, nx] < 20.0:
                    bg_mask[ny, nx] = True
                    q.append((ny, nx))

    if cut_interior_white:
        pure_white_hole = (~bg_mask) & (min_c > 240.0) & (chroma < 12.0)
        visited = np.zeros((h, w), dtype=bool)
        ys, xs = np.nonzero(pure_white_hole)
        for sy, sx in zip(ys.tolist(), xs.tolist()):
            if visited[sy, sx]:
                continue
            comp = []
            cq = deque([(sy, sx)])
            visited[sy, sx] = True
            while cq:
                cy, cx = cq.popleft()
                comp.append((cy, cx))
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < h and 0 <= nx < w and pure_white_hole[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        cq.append((ny, nx))
            if len(comp) >= min_hole_px:
                for cy, cx in comp:
                    bg_mask[cy, cx] = True

    bg_img = Image.fromarray((bg_mask.astype(np.uint8) * 255), "L")
    dilated_bg = np.asarray(bg_img.filter(ImageFilter.MaxFilter(5)), dtype=np.uint8) > 0
    edge_band = dilated_bg & (~bg_mask)

    alpha = np.where(bg_mask, 0.0, 1.0).astype(np.float32)
    edge_alpha = np.clip(np.maximum((dist - 14.0) / 38.0, (chroma - 8.0) / 32.0), 0.0, 1.0)
    alpha = np.where(edge_band, edge_alpha, alpha)

    rgb = arr.copy()
    semi = (alpha > 0.01) & (alpha < 0.99)
    a_safe = np.maximum(alpha[..., None], 0.14)
    decontam = np.clip((rgb - (1.0 - alpha[..., None]) * 255.0) / a_safe, 0.0, 255.0)
    rgb = np.where(semi[..., None], decontam, rgb)
    rgb = np.where(alpha[..., None] <= 0.01, 0.0, rgb)

    rgba = np.dstack([rgb, alpha * 255.0]).astype(np.uint8)
    full_im = Image.fromarray(rgba, "RGBA")

    bbox = full_im.split()[3].point(lambda p: 255 if p > 12 else 0).getbbox()
    cropped = full_im.crop(bbox) if bbox else full_im
    cw, ch = cropped.size
    target_box = int(round(256 * 0.88))
    scale = min(target_box / cw, target_box / ch)
    nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))

    c_arr = np.asarray(cropped, dtype=np.float32)
    a_norm = c_arr[..., 3:4] / 255.0
    prem = np.concatenate([c_arr[..., :3] * a_norm, c_arr[..., 3:4]], axis=2)
    prem_im = Image.fromarray(np.clip(prem, 0, 255).astype(np.uint8), "RGBA")
    resized_prem = np.asarray(prem_im.resize((nw, nh), Image.Resampling.LANCZOS), dtype=np.float32)
    ra = resized_prem[..., 3:4] / 255.0
    unprem_rgb = np.where(ra > 1e-3, np.clip(resized_prem[..., :3] / np.maximum(ra, 1e-3), 0, 255), 0.0)
    final_crop = Image.fromarray(np.concatenate([unprem_rgb, resized_prem[..., 3:4]], axis=2).astype(np.uint8), "RGBA")

    out_im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    out_im.paste(final_crop, ((256 - nw) // 2, (256 - nh) // 2), final_crop)

    out_path = OUT_UI / out_name
    out_im.save(out_path, "PNG", optimize=True)
    print(f"Saved {out_path} ({out_im.size}, corner={out_im.getpixel((2, 2))})")
    return out_im


def main():
    icons = []
    labels = []
    for name, (src, cut_holes, min_px) in RAW_INPUTS.items():
        icons.append(extract_rgba_icon(src, name, cut_holes, min_px))
        labels.append(Path(name).stem)

    qa_w, qa_h = 1040, 360
    qa = Image.new("RGB", (qa_w, qa_h), (16, 20, 26))
    draw = ImageDraw.Draw(qa)
    for i, (icon, label) in enumerate(zip(icons, labels)):
        x = 52 + i * 336
        y = 64
        draw.rounded_rectangle([x - 10, y - 10, x + 266, y + 266], radius=10, fill=(24, 22, 18), outline=(180, 144, 80), width=2)
        qa.paste(icon, (x, y), icon)
        draw.text((x, y - 28), label, fill=(232, 210, 155))
    qa_path = QA_DIR / "OUTPOST_OVERHAUL_ICONS_QA.png"
    qa.save(qa_path, "PNG")
    print(f"QA sheet saved: {qa_path}")


if __name__ == "__main__":
    main()
