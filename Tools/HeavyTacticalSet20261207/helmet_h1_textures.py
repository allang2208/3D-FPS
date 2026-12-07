"""Copy preserved Shadow Graphite V2 helmet textures -> HeavyTacticalSet20261207/Helmet/Textures (H1_*),
author crisp `TS01-H HEAVY BALLISTIC` side patch (H1_Label), and write Helmet/surfaces.json (+ BlastVisor)."""
import hashlib
import json
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

P = Path(r"D:\FPS3D\FPSGAME")
SG_SRC = P / "SourceAssets/ModernTacticalSet20261113/Design/FutureShadowGraphiteSet/HelmetV2_ShadowGraphite_Textures"
OUT = P / "SourceAssets/HeavyTacticalSet20261207/Helmet"
TEX_OUT = OUT / "Textures"
TEX_OUT.mkdir(parents=True, exist_ok=True)


def sha256_file(fp):
    return hashlib.sha256(Path(fp).read_bytes()).hexdigest()


def unit_noise(rng, n, sigma):
    f = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), sigma, mode="wrap")
    return np.clip((f - f.mean()) / max(float(f.std()), 1e-7), -3.0, 3.0) / 3.0


def height_to_normal_gl(h, span_cm, max_slope=0.62, lp_sigma=0.6):
    n = h.shape[0]
    h_lp = gaussian_filter(h.astype(np.float32), lp_sigma, mode="wrap") if lp_sigma > 0 else h.astype(np.float32)
    px = span_cm / float(n)
    dx = (np.roll(h_lp, -1, axis=1) - np.roll(h_lp, 1, axis=1)) / (2.0 * px)
    dy = (np.roll(h_lp, -1, axis=0) - np.roll(h_lp, 1, axis=0)) / (2.0 * px)
    slope = np.sqrt(dx * dx + dy * dy)
    cap = np.maximum(1.0, slope / max_slope)
    dx /= cap
    dy /= cap
    nrm = np.stack((-dx, dy, np.ones_like(dx)), axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    return np.uint8(np.clip(np.rint((nrm * 0.5 + 0.5) * 255.0), 0, 255)), float(nrm[:, :, 2].mean())


def build_h1_label():
    """Crisp subdued Shadow Graphite PVC/Velcro side patch: `TS01-H / HEAVY BALLISTIC`."""
    n = 1024
    rng = np.random.default_rng(202612071)
    peb = unit_noise(rng, n, 1.8)
    macro = unit_noise(rng, n, 24.0)

    art = Image.new("L", (n, n), 0)
    dr = ImageDraw.Draw(art)
    # Crisp stitched/molded double perimeter border
    dr.rounded_rectangle([38, 62, n - 38, n - 62], radius=28, outline=215, width=14)
    dr.rounded_rectangle([68, 92, n - 68, n - 92], radius=18, outline=130, width=6)

    font_p = r"C:\Windows\Fonts\bahnschrift.ttf"
    if not Path(font_p).is_file():
        font_p = r"C:\Windows\Fonts\arialbd.ttf"

    def paste_txt(txt, y_top, target_w, target_h, fill):
        fnt = ImageFont.truetype(font_p, 220)
        bb = fnt.getbbox(txt)
        g = Image.new("L", (bb[2] - bb[0] + 12, bb[3] - bb[1] + 12), 0)
        ImageDraw.Draw(g).text((4 - bb[0], 4 - bb[1]), txt, font=fnt, fill=fill, stroke_width=3)
        g = g.resize((target_w, target_h), Image.Resampling.LANCZOS)
        art.paste(g, ((n - target_w) // 2, y_top))

    paste_txt("TS01-H", 185, 680, 270, 240)
    dr.rectangle([140, 505, n - 140, 522], fill=185)
    paste_txt("HEAVY BALLISTIC", 565, 640, 120, 210)
    paste_txt("CLASS-5 / SHADOW SPEC", 725, 560, 72, 165)

    rel = np.asarray(art, dtype=np.float32) / 255.0
    rel_sm = gaussian_filter(rel, 1.3)
    h = 0.012 * rel_sm + 0.0028 * peb

    # Matte obsidian PVC backing + crisp subdued slate-silver raised lettering
    bg_rgb = np.array([34.0, 37.0, 41.0], np.float32)
    fg_rgb = np.array([154.0, 160.0, 168.0], np.float32)
    bc = bg_rgb[None, None, :] * (1.0 + 0.05 * peb[:, :, None] + 0.025 * macro[:, :, None])
    bc = bc * (1.0 - 0.88 * rel[:, :, None]) + fg_rgb[None, None, :] * (0.88 * rel[:, :, None])

    ao = np.clip(0.95 - 0.14 * np.abs(rel - rel_sm) - 0.04 * np.maximum(-peb, 0.0), 0.72, 1.0)
    rough = np.clip(0.76 - 0.22 * rel + 0.04 * peb, 0.42, 0.88)
    metal = np.clip(0.06 * rel, 0.0, 0.12)

    nrm_u8, zm = height_to_normal_gl(h, 6.0, max_slope=0.58, lp_sigma=0.6)
    bc_u8 = np.uint8(np.clip(np.rint(bc), 0, 255))
    orm_u8 = np.uint8(np.clip(np.rint(np.stack([ao, rough, metal], axis=-1) * 255.0), 0, 255))

    shas = {}
    for ch, arr in (("BaseColor", bc_u8), ("NormalGL", nrm_u8), ("ORM", orm_u8)):
        fp = TEX_OUT / f"H1_Label_{ch}.png"
        Image.fromarray(arr).save(fp, compress_level=3)
        shas[ch] = sha256_file(fp)
    return shas, zm, [round(float(bc_u8[:, :, c].mean()), 1) for c in range(3)]


def main():
    meta = json.loads((SG_SRC / "surfaces.json").read_text(encoding="utf-8"))
    out_meta = {}

    for name, info in meta.items():
        entry = dict(info)
        if name == "Label":
            shas, zm, mean_srgb = build_h1_label()
            entry["sha256"] = shas
            entry["normal_z_mean"] = round(zm, 4)
            entry["base_srgb"] = mean_srgb
            entry["base_linear"] = [round(((c / 255.0 + 0.055) / 1.055) ** 2.4, 4) for c in mean_srgb]
            print(f"  AUTHORED H1_Label (TS01-H HEAVY BALLISTIC) sRGB={mean_srgb} normZ={zm:.4f}")
        else:
            shas = {}
            for ch in ("BaseColor", "NormalGL", "ORM"):
                src = SG_SRC / f"V2_{name}_{ch}.png"
                dst = TEX_OUT / f"H1_{name}_{ch}.png"
                shutil.copy2(src, dst)
                shas[ch] = sha256_file(dst)
            entry["sha256"] = shas
            print(f"  COPIED   H1_{name:12s} sRGB={entry.get('base_srgb')}")
        out_meta[name] = entry

    # Add BlastVisor polycarbonate optical metadata (material built procedurally in UE5 as translucent surface glass)
    out_meta["BlastVisor"] = {
        "resolution": 0,
        "tile_cm": 12.0,
        "base_srgb": [168.0, 182.0, 196.0],
        "base_linear": [0.39, 0.46, 0.55],
        "roughness": 0.045,
        "metallic": 0.0,
        "specular": 0.92,
        "sheen": 0.0,
        "translucent_polycarbonate": True,
        "opacity_center": 0.14,
        "opacity_edge": 0.68,
    }

    (OUT / "surfaces.json").write_text(json.dumps(out_meta, indent=2), encoding="utf-8")
    print("H1_HELMET_TEXTURES_READY:", len(out_meta), "families ->", OUT / "surfaces.json")


if __name__ == "__main__":
    main()
