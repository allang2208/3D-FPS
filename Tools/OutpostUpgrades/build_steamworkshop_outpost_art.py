"""Process Redridge Steam Workshop outpost camp plate (672x322 RGB JPG) and 4 RGBA track icons (256x256 PNG).
Preserves raw editable originals in F:/FPSGAMEData/ArtProduction/SourceAssets/UI/SteamWorkshopOutpost20261225/
and outputs a dark-UI alpha QA sheet in F:/FPSGAMEData/ArtReviews/ColdSteelUI/SteamWorkshopOutpost20261225/.
"""
from pathlib import Path
import shutil
from collections import deque
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BRAIN = Path(r"C:/Users/allan/.gemini/antigravity/brain/2fad6215-ef05-470d-9a4a-e5610520c537")
OUT_UI = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelUI/OutpostUpgrades")
SRC_ARCHIVE = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/SteamWorkshopOutpost20261225")
QA_DIR = Path(r"F:/FPSGAMEData/ArtReviews/ColdSteelUI/SteamWorkshopOutpost20261225")

SRC_ARCHIVE.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

PLATE_SRC = BRAIN / "raw_steamworkshop_plate_1798159821978.jpg"
ICON_SRCS = {
    "steamworkshop_scale.png": BRAIN / "raw_steamworkshop_scale_1798159815715.jpg",
    "steamworkshop_ammo.png": BRAIN / "raw_steamworkshop_ammo_v3_1798159868276.jpg",
    "steamworkshop_components.png": BRAIN / "raw_steamworkshop_components_1798159817838.jpg",
    "steamworkshop_ordnance.png": BRAIN / "raw_steamworkshop_ordnance_1798159818682.jpg",
}


def build_camp_plate():
    shutil.copy2(PLATE_SRC, SRC_ARCHIVE / "SteamWorkshopCamp_raw.jpg")
    im = Image.open(PLATE_SRC).convert("RGB")
    w, h = im.size
    im = im.crop((6, 6, w - 6, h - 6))
    arr = np.asarray(im, dtype=np.float32)

    edge_samples = np.concatenate([
        arr[:24, :24].reshape(-1, 3),
        arr[:24, -24:].reshape(-1, 3),
        arr[-24:, :24].reshape(-1, 3),
        arr[-24:, -24:].reshape(-1, 3),
    ], axis=0)
    bg_rgb = np.median(edge_samples, axis=0)
    # Match IronMineCamp.jpg / QuarryCamp.jpg / HunterLodgeCamp.jpg dark slate backdrop (34, 39, 43)
    target_bg = np.array([34.0, 39.0, 43.0], dtype=np.float32)
    delta = target_bg - bg_rgb
    if np.max(np.abs(delta)) < 24.0:
        bg_dist = np.sqrt(np.mean((arr - bg_rgb) ** 2, axis=2))
        w_bg = np.clip(1.0 - (bg_dist - 6.0) / 28.0, 0.0, 1.0)[..., None]
        arr = np.clip(arr + delta * (0.35 + 0.65 * w_bg), 0, 255)
        bg_rgb = target_bg
    im = Image.fromarray(arr.astype(np.uint8), "RGB")

    # Fit full diorama cleanly inside 672x322 matching IronMineCamp.jpg framing
    tw, th = 672, 322
    cw, ch = im.size
    scale = (th * 0.96) / ch
    nw = int(round(cw * scale))
    nh = int(round(ch * scale))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGB", (tw, th), tuple(int(round(c)) for c in bg_rgb))
    ox = (tw - nw) // 2
    oy = (th - nh) // 2
    canvas.paste(resized, (ox, oy))

    if ox > 2:
        c_arr = np.asarray(canvas, dtype=np.float32)
        blend_w = 20
        for i in range(blend_w):
            t = i / float(blend_w)
            c_arr[:, ox + i] = bg_rgb * (1.0 - t) + c_arr[:, ox + i] * t
            c_arr[:, ox + nw - 1 - i] = bg_rgb * (1.0 - t) + c_arr[:, ox + nw - 1 - i] * t
        if oy > 1:
            for j in range(min(8, nh // 10)):
                t = j / float(min(8, nh // 10))
                c_arr[oy + j, :] = bg_rgb * (1.0 - t) + c_arr[oy + j, :] * t
                c_arr[oy + nh - 1 - j, :] = bg_rgb * (1.0 - t) + c_arr[oy + nh - 1 - j, :] * t
        canvas = Image.fromarray(np.clip(c_arr, 0, 255).astype(np.uint8), "RGB")

    out_path = OUT_UI / "SteamWorkshopCamp.jpg"
    canvas.save(out_path, "JPEG", quality=94, subsampling=0)
    print(f"Saved {out_path} ({canvas.size}, corner={canvas.getpixel((4, 4))})")
    return canvas


def extract_rgba_icon(src_path: Path, out_name: str, cut_interior_white: bool = False, min_hole_px: int = 80):
    shutil.copy2(src_path, SRC_ARCHIVE / f"{Path(out_name).stem}_raw.jpg")
    im = Image.open(src_path).convert("RGB")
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
        pure_white_hole = (~bg_mask) & (min_c > 236.0) & (chroma < 14.0)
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
    plate = build_camp_plate()
    hole_cfg = {
        "steamworkshop_scale.png": (True, 25),       # gear cutouts + valve spokes
        "steamworkshop_ammo.png": (True, 40),        # gaps between cartridges / die
        "steamworkshop_components.png": (True, 30),  # handle opening + caliper gap
        "steamworkshop_ordnance.png": (False, 200),  # protect specular crystal highlights
    }
    icons = [
        extract_rgba_icon(src, name, hole_cfg[name][0], hole_cfg[name][1])
        for name, src in ICON_SRCS.items()
    ]

    qa_w, qa_h = 1400, 760
    qa = Image.new("RGB", (qa_w, qa_h), (16, 20, 26))
    draw = ImageDraw.Draw(qa)

    ref_plate = Image.open(OUT_UI / "IronMineCamp.jpg").convert("RGB")
    qa.paste(ref_plate, (20, 34))
    qa.paste(plate, (708, 34))
    draw.rectangle([19, 33, 20 + 672, 34 + 322], outline=(90, 100, 112), width=1)
    draw.rectangle([707, 33, 708 + 672, 34 + 322], outline=(204, 164, 92), width=2)
    draw.text((22, 12), "Reference: IronMineCamp.jpg (672x322)", fill=(170, 180, 190))
    draw.text((710, 12), "New: SteamWorkshopCamp.jpg (672x322)", fill=(238, 204, 128))

    labels = [
        "steamworkshop_scale (T28)",
        "steamworkshop_ammo (T29)",
        "steamworkshop_components (T30)",
        "steamworkshop_ordnance (T31)",
    ]
    for i, (icon, label) in enumerate(zip(icons, labels)):
        x = 52 + i * 336
        y = 394
        draw.rounded_rectangle([x - 10, y - 10, x + 266, y + 266], radius=10, fill=(24, 22, 18), outline=(180, 144, 80), width=2)
        qa.paste(icon, (x, y), icon)
        draw.text((x, y - 28), label, fill=(232, 210, 155))
        # Also show actual 48x48 UI icon-well preview below!
        sx = x + 100
        sy = y + 284
        draw.rounded_rectangle([sx - 4, sy - 4, sx + 52, sy + 52], radius=6, fill=(24, 22, 18), outline=(180, 144, 80), width=1)
        mini = icon.resize((48, 48), Image.Resampling.LANCZOS)
        qa.paste(mini, (sx, sy), mini)
        draw.text((sx + 60, sy + 16), "48px UI", fill=(165, 172, 182))

    qa_path = QA_DIR / "STEAMWORKSHOP_OUTPOST_ART_QA.png"
    qa.save(qa_path, "PNG")
    print(f"QA sheet saved: {qa_path}")


if __name__ == "__main__":
    main()
