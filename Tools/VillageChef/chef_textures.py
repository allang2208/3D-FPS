"""Generate 2K photoreal PBR textures for Village Chef (White Double-Breasted Coat, Pinstripe Apron,
Burgundy Neckerchief, Charcoal Trousers, Leather Kitchen Boots, and Head-Matched Skin)."""
from pathlib import Path
import json
import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DONOR = ROOT / "SourceAssets/VillageCarpenterNPC/Outfit/Textures"
OUT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/NPC/VillageChefNPC20261207/Textures")


def save(slot, kind, arr):
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.uint8(np.clip(np.round(arr), 0, 255))).save(
        OUT / f"T_Chef_{slot}_{kind}.png", compress_level=4
    )


def tile(slot, kind, x, y):
    with Image.open(DONOR / f"T_Carpenter_{slot}_{kind}.png") as im:
        source = np.asarray(im.convert("RGB"))
    return cv2.remap(
        source,
        (x % 1.0 * source.shape[1]).astype("f"),
        (y % 1.0 * source.shape[0]).astype("f"),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_WRAP,
    )


def noise(rng, u, v, width, height):
    field = rng.standard_normal((height, width)).astype("f")
    return cv2.remap(
        field,
        (u * width).astype("f"),
        (v * height).astype("f"),
        cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_WRAP,
    )


def dye_tile(slot, donor, pigment, contrast=0.85, rough_bias=0.0, rough_scale=1.0, out_size=1024):
    for kind in ("BC", "N", "ORM"):
        with Image.open(DONOR / f"T_Carpenter_{donor}_{kind}.png") as im:
            im = im.convert("RGB")
            if out_size and im.size[0] != out_size:
                im = im.resize((out_size, out_size), Image.Resampling.LANCZOS)
            data = np.asarray(im).astype(np.float32)
        if kind == "BC":
            avg = data.reshape(-1, 3).mean(0)
            value = data / np.maximum(avg, 1.0)
            data = np.asarray(pigment, dtype=np.float32) * (1.0 + contrast * (value - 1.0))
        elif kind == "N":
            # Flip green channel to OpenGL convention (UE import flips back cleanly).
            data[:, :, 1] = 255.0 - data[:, :, 1]
        elif kind == "ORM":
            data[:, :, 1] = np.clip(data[:, :, 1] * rough_scale + rough_bias, 25.0, 250.0)
        save(slot, kind, data)


def chef_coat_textures(seed=4201):
    """Crisp warm ivory-white heavy cotton twill for the double-breasted chef coat."""
    h = w = 2048
    v, u = np.mgrid[0:h, 0:w].astype(np.float32)
    u /= w
    v /= h
    rng = np.random.default_rng(seed)

    # Diagonal 2/2 cotton twill weave + donor linen micro-relief blended gently
    grain_bc = tile("Linen", "BC", u * 2.0, v * 2.0).astype(np.float32)
    grain_lum = grain_bc.mean(2) / max(float(grain_bc.mean()), 1.0) - 1.0
    twill_phase = (u * 260.0 + v * 260.0) * (2.0 * np.pi)
    twill_rib = np.sin(twill_phase) * 0.5 + 0.5
    cross_yarn = np.sin((u * 260.0 - v * 260.0) * (2.0 * np.pi)) * 0.5 + 0.5
    weave = 0.65 * twill_rib + 0.35 * cross_yarn - 0.5

    soft_cloud = noise(rng, u, v, 14, 14)
    micro = noise(rng, u, v, 240, 240)

    # Realistic warm ivory-white cotton (NEVER blown-out 255 plastic!)
    base_rgb = np.array([224.0, 219.0, 208.0], dtype=np.float32)
    mod = 1.0 + 0.32 * grain_lum + 0.022 * weave + 0.018 * soft_cloud + 0.010 * micro
    bc = np.clip(base_rgb[None, None, :] * mod[:, :, None], 165.0, 242.0)
    save("Coat", "BC", bc)

    # Slightly crisper collar/cuff ivory cotton
    cuff_rgb = np.array([229.0, 224.0, 214.0], dtype=np.float32)
    save("Cuff", "BC", np.clip(cuff_rgb[None, None, :] * mod[:, :, None], 172.0, 245.0))

    # Crisp twill + linen normal (OpenGL Y+)
    n_base = tile("Linen", "N", u * 2.0, v * 2.0).astype(np.float32)
    n_base[:, :, 1] = 255.0 - n_base[:, :, 1]
    nx = (n_base[:, :, 0] - 128.0) * 0.58 + np.cos(twill_phase) * 9.5
    ny = (n_base[:, :, 1] - 128.0) * 0.58 + np.cos(twill_phase) * 9.5
    nz = np.sqrt(np.maximum(1.0, 127.0 ** 2 - np.clip(nx ** 2 + ny ** 2, 0.0, 125.0 ** 2)))
    normal = np.stack([128.0 + nx, 128.0 + ny, 128.0 + nz], axis=2)
    save("Coat", "N", normal)
    save("Cuff", "N", normal)

    # Matte heavy cotton roughness 0.80 - 0.90, subtle AO in twill grooves, 0 metallic
    ao = np.clip(245.0 + 9.0 * weave + 14.0 * grain_lum, 205.0, 255.0)
    rough = np.clip(212.0 - 8.0 * weave + 6.0 * soft_cloud + 10.0 * micro, 194.0, 236.0)
    metal = np.zeros_like(ao)
    orm = np.stack([ao, rough, metal], axis=2)
    save("Coat", "ORM", orm)
    save("Cuff", "ORM", orm)


def chef_apron_and_towel(seed_apron=5317, seed_towel=6093):
    """Dark charcoal vertical butcher-stripe bistro waist apron + cream/burgundy check towel."""
    # 1. Bistro Waist Apron (2048 x 2048)
    h, w = 2048, 2048
    v, u = np.mgrid[0:h, 0:w].astype(np.float32)
    u /= w
    v /= h
    rng = np.random.default_rng(seed_apron)

    sx, sy = 3.6, 2.8
    grain = tile("Canvas", "BC", u * sx, v * sy).astype(np.float32)
    light = grain.mean(2) / max(float(grain.mean()), 1.0) - 1.0
    cloud = noise(rng, u, v, 14, 18)
    fine = noise(rng, u, v, 260, 220)

    # Classic French/European chef butcher vertical pinstripe:
    # Dark charcoal slate base with fine crisp double-chalk ivory stripes running vertically (u-periodic)
    wobble = 0.00045 * noise(rng, u, v, 12, 28)
    stripe_phase = ((u + wobble) * 34.0) % 1.0
    thin_pair = ((np.abs(stripe_phase - 0.14) < 0.038) | (np.abs(stripe_phase - 0.24) < 0.038)).astype(np.float32)
    # Subtle woven bottom hem border stripe near v = 0.92
    hem_bar = (np.abs(v - 0.915) < 0.009).astype(np.float32)
    stripe_mask = np.clip(thin_pair * 0.85 + hem_bar * 0.92, 0.0, 1.0)

    charcoal = np.array([38.0, 41.0, 48.0], dtype=np.float32)
    ivory = np.array([176.0, 172.0, 164.0], dtype=np.float32)
    pigment = charcoal[None, None, :] * (1.0 - stripe_mask[:, :, None]) + ivory[None, None, :] * stripe_mask[:, :, None]
    pigment *= (1.0 + 0.72 * light + 0.035 * cloud + 0.015 * fine)[:, :, None]

    # Very restrained, realistic faint flour/kitchen warmth on front hand-wipe zone (u ~ 0.45..0.60, v ~ 0.16..0.38)
    blot = 0.24 * np.exp(-((u - 0.48) / 0.14) ** 2 - ((v - 0.25) / 0.14) ** 2)
    dust = np.clip(blot * (0.55 + 0.35 * cloud + 0.25 * fine), 0.0, 0.28)
    bc = pigment * (1.0 - dust[:, :, None]) + np.array([218.0, 210.0, 195.0]) * dust[:, :, None]
    save("Apron", "BC", bc)

    n_apron = tile("Canvas", "N", u * sx, v * sy).astype(np.float32)
    n_apron[:, :, 1] = 255.0 - n_apron[:, :, 1]
    save("Apron", "N", n_apron)

    orm_apron = tile("Canvas", "ORM", u * sx, v * sy).astype(np.float32)
    orm_apron[:, :, 1] = np.clip(orm_apron[:, :, 1] + 10.0 * dust, 188.0, 245.0)
    save("Apron", "ORM", orm_apron)

    # 2. Folded Left-Hip Kitchen Towel (1024 x 1536) — warm cream with burgundy woven stripes
    ht, wt = 1536, 1024
    vt, ut = np.mgrid[0:ht, 0:wt].astype(np.float32)
    ut /= wt
    vt /= ht
    rng2 = np.random.default_rng(seed_towel)
    t_grain = tile("Linen", "BC", ut * 1.0, vt * 1.7).astype(np.float32)
    t_light = t_grain.mean(2) / max(float(t_grain.mean()), 1.0) - 1.0
    t_cloud = noise(rng2, ut, vt, 14, 18)
    warp = ut + 0.0012 * noise(rng2, ut, vt, 16, 10)
    weft = vt + 0.0010 * noise(rng2, ut, vt, 18, 12)
    stripes = (
        (np.abs(warp - 0.14) < 0.012)
        | (np.abs(warp - 0.19) < 0.022)
        | (np.abs(warp - 0.245) < 0.009)
        | (np.abs(warp - 0.85) < 0.014)
        | (np.abs(weft - 0.88) < 0.010)
        | (np.abs(weft - 0.92) < 0.012)
    )
    cream = np.array([212.0, 203.0, 188.0], dtype=np.float32)
    burgundy = np.array([124.0, 38.0, 42.0], dtype=np.float32)
    t_bc = cream[None, None, :] + stripes[:, :, None] * (burgundy - cream)[None, None, :]
    t_bc *= (1.0 + 0.65 * t_light + 0.028 * t_cloud)[:, :, None]
    save("Towel", "BC", t_bc)

    n_towel = tile("Linen", "N", ut * 1.0, vt * 1.7).astype(np.float32)
    n_towel[:, :, 1] = 255.0 - n_towel[:, :, 1]
    save("Towel", "N", n_towel)

    orm_towel = tile("Linen", "ORM", ut * 1.0, vt * 1.7).astype(np.float32)
    orm_towel[:, :, 1] = np.clip(orm_towel[:, :, 1], 195.0, 242.0)
    save("Towel", "ORM", orm_towel)


def skin_maps(head_skin_ratio=None):
    """Build forearm/hand Skin & NativeNeck PBR maps synced to the Meshy Chef head skin tone."""
    native = ROOT / "SourceAssets/JasonStrong20261117"
    textures = native / "R2_LongLegs/textures"
    size = 2048
    if head_skin_ratio is None:
        head_skin_ratio = np.array([1.0, 1.0, 1.0], dtype=np.float32)
    else:
        head_skin_ratio = np.asarray(head_skin_ratio, dtype=np.float32)

    def linear_srgb(c):
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    def srgb_from_linear(c):
        c = np.clip(c, 0.0, 1.0)
        return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)

    for garment, source, normal, packed in (
        ("Skin", "T_Jason_body.png", "T_Body_N.png", "T_Body_SRMF.png"),
        ("NativeNeck", "T_Jason_head.png", "T_Head_LOD2_N.png", "T_Head_SRMF.png"),
    ):
        with Image.open(textures / source) as im:
            raw = np.asarray(im.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)).astype(np.float32) / 255.0
        lin = linear_srgb(raw) * head_skin_ratio[None, None, :]
        color = srgb_from_linear(lin) * 255.0
        save(garment, "BC", color)

        with Image.open(textures / normal) as im:
            n = np.asarray(im.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)).copy()
        n[:, :, 1] = 255 - n[:, :, 1]
        save(garment, "N", n)

        with Image.open(textures / packed) as im:
            native_r = np.asarray(im.getchannel("G").resize((size, size), Image.Resampling.LANCZOS)).astype(np.float32)
        floor, span = (0.52, 0.36) if garment == "Skin" else (0.58, 0.34)
        rough = floor * 255.0 + span * native_r
        save(garment, "ORM", np.stack((np.full_like(rough, 255.0), rough, np.zeros_like(rough)), axis=2))


def generate_all(head_skin_ratio=None):
    OUT.mkdir(parents=True, exist_ok=True)
    chef_coat_textures()
    chef_apron_and_towel()
    swatches = {
        "Trim":        ("Canvas", (38, 40, 46), 0.70, 0.0, 1.0),
        "Neckerchief": ("Linen",  (84, 18, 25), 0.78, -6.0, 1.0),
        "Button":      ("Saddle", (28, 28, 32), 0.65, -75.0, 0.65),
        "Thread":      ("Thread", (196, 191, 182), 0.75, 0.0, 1.0),
        "Sash":        ("Canvas", (36, 39, 46), 0.80, 0.0, 1.0),
        "Pants":       ("Twill",  (34, 37, 43), 0.82, 0.0, 1.0),
        "Boot":        ("Boot",   (52, 36, 28), 0.90, -18.0, 0.92),
        "Sole":        ("Sole",   (32, 28, 26), 0.80, 12.0, 1.0),
    }
    for slot, (donor, pigment, contrast, rbias, rscale) in swatches.items():
        dye_tile(slot, donor, pigment, contrast=contrast, rough_bias=rbias, rough_scale=rscale, out_size=1024)
    skin_maps(head_skin_ratio=head_skin_ratio)
    print(f"CHEF_TEXTURES_OK -> {OUT}", flush=True)


if __name__ == "__main__":
    generate_all()
