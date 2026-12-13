"""Black Falcon R6 (Plan A — Magic-Crystal Cold-Steel Tactical) 2K PBR & Crystal Surface Generator.

Produces 6 cohesive, tileable 2048x2048 PBR material packs (no baked lighting):
  1. BF_Coat       Dark CNC Titanium-Steel Receiver & Dust Cover (metallic 0.84, rough ~0.38)
  2. BF_Steel      Dark Hard-Anodized CNC Billet Handguard & Rails (metallic 0.90, rough ~0.32)
  3. BF_ForeBand   Brushed Cold-Titanium Chamfer Borders & Armor Bridges (metallic 0.93, rough ~0.28)
  4. BF_CobaltTrim Deep Sapphire-Cobalt Anodized Titanium Hardware & Collars (metallic 0.90, rough ~0.26)
  5. BF_Liner      Deep Forged Obsidian Inner Steel & Grip Throat (metallic 0.55, rough ~0.40)
  6. BF_Crystal    Faceted Royal-Sapphire Magic Crystal with Glowing Ice-Blue Veins
                   (matched to FPSGAME magic_crystal_ore / magicCrystalIngot & Concept A)

Outputs -> F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R6/Surface/
"""
from io import BytesIO
import hashlib
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image

PROJECT = Path(__file__).resolve().parents[4]
ART = (PROJECT / "Content").resolve().parent / "ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
FINISH_REVISION = "r6.0-magic-crystal-coldsteel"
N = 2048


def periodic_field(sx: float, sy: float, seed: int, size: int = N) -> np.ndarray:
    """Periodic Gaussian-filtered zero-mean unit-std noise field."""
    white = np.random.default_rng(seed).standard_normal((size, size))
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    filt = np.exp(-2.0 * (np.pi ** 2) * ((fx * sx) ** 2 + (fy * sy) ** 2))
    out = np.real(np.fft.ifft2(np.fft.fft2(white) * filt))
    return (out - out.mean()) / (out.std() + 1e-9)


def normal_from_height(h: np.ndarray, strength: float) -> np.ndarray:
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    n = np.dstack([-dx, dy, np.ones_like(h)])  # OpenGL (+Y up)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return np.clip(np.rint((n * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)


def write_png(path: Path, values: np.ndarray) -> None:
    data = BytesIO()
    Image.fromarray(values).save(data, format="PNG")
    enc = data.getvalue()
    if not path.is_file() or path.read_bytes() != enc:
        tmp = path.with_name(path.name + "." + uuid4().hex)
        tmp.write_bytes(enc)
        tmp.replace(path)


def periodic_voronoi_veins(num_pts: int, seed: int, size: int = 1024, warp_amp: float = 0.032) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Tileable 2D Voronoi F1, (F2-F1) edge-vein distance, and cell IDs with domain warping."""
    rng = np.random.default_rng(seed)
    pts = rng.random((num_pts, 2), dtype=np.float32)

    gy, gx = np.meshgrid(
        np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32),
        np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32),
        indexing="ij",
    )
    # Domain warp for organic crystal cleavage & lightning fracture veins (like magic_crystal_ore!)
    wx = periodic_field(26.0, 26.0, seed + 101, size).astype(np.float32) * warp_amp
    wy = periodic_field(26.0, 26.0, seed + 202, size).astype(np.float32) * warp_amp
    wx += periodic_field(7.0, 7.0, seed + 303, size).astype(np.float32) * (warp_amp * 0.35)
    wy += periodic_field(7.0, 7.0, seed + 404, size).astype(np.float32) * (warp_amp * 0.35)
    ux = (gx + wx) % 1.0
    uy = (gy + wy) % 1.0

    f1 = np.full((size, size), 1e9, dtype=np.float32)
    f2 = np.full((size, size), 1e9, dtype=np.float32)
    cid = np.zeros((size, size), dtype=np.int32)

    # Vectorized periodic distance evaluation over seed points
    for idx in range(num_pts):
        dx = np.abs(ux - pts[idx, 0])
        dx = np.minimum(dx, 1.0 - dx)
        dy = np.abs(uy - pts[idx, 1])
        dy = np.minimum(dy, 1.0 - dy)
        d2 = dx * dx + dy * dy
        m1 = d2 < f1
        m2 = (~m1) & (d2 < f2)
        f2 = np.where(m1, f1, np.where(m2, d2, f2))
        f1 = np.where(m1, d2, f1)
        cid = np.where(m1, idx, cid)

    d1 = np.sqrt(f1)
    d2 = np.sqrt(f2)
    edge = d2 - d1
    return d1, edge, cid


def build_metal_height(kind: str) -> tuple[np.ndarray, np.ndarray, float]:
    low = periodic_field(240.0, 240.0, 11)
    med = periodic_field(48.0, 48.0, 17)
    if kind == "cnc_titanium":
        # Fine bead-blasted titanium + subtle directional CNC tool passes + micro wear variation
        h = 0.50 * periodic_field(2.2, 2.2, 21) + 0.30 * periodic_field(44.0, 1.5, 22) + 0.20 * periodic_field(8.0, 8.0, 23)
        return h, 0.65 * low + 0.35 * med, 0.95
    if kind == "brushed_billet":
        # Dark anodized billet aluminum with crisp axial brushed grain along gun axis
        h = 0.68 * periodic_field(85.0, 1.3, 31) + 0.22 * periodic_field(3.0, 3.0, 32) + 0.10 * med
        return h, 0.70 * low + 0.30 * med, 0.65
    if kind == "cold_titanium":
        # Brighter satin brushed titanium for bevel borders & interlocking sight bridges
        h = 0.72 * periodic_field(95.0, 1.2, 41) + 0.28 * periodic_field(2.4, 2.4, 42)
        return h, 0.75 * low + 0.25 * med, 0.55
    if kind == "cobalt_anodized":
        # Ultra-fine dark cobalt anodized titanium hardware & collars
        h = 0.55 * periodic_field(2.0, 2.0, 51) + 0.30 * periodic_field(35.0, 1.6, 52) + 0.15 * periodic_field(7.0, 7.0, 53)
        return h, 0.70 * low + 0.30 * med, 0.60
    # obsidian_liner
    h = 0.65 * periodic_field(4.5, 4.5, 61) + 0.35 * periodic_field(14.0, 14.0, 62)
    return h, low, 0.40


# name: (srgb tint, roughness, rough_var, metallic, kind, color_var, micro_scratches)
# Calibrated to AAA dark obsidian-gunmetal tactical steel (Concept A: zero washed-out silver/chrome!)
METAL_FINISHES = {
    "BF_Coat":       ((25, 28, 33),  0.45, 0.052, 0.72, "cnc_titanium",    2.6, True),
    "BF_Steel":      ((20, 23, 28),  0.39, 0.042, 0.80, "brushed_billet",  2.0, True),
    "BF_ForeBand":   ((44, 50, 60),  0.35, 0.036, 0.85, "cold_titanium",   2.4, False),
    "BF_CobaltTrim": ((18, 36, 68),  0.33, 0.034, 0.84, "cobalt_anodized", 2.4, False),
    "BF_Liner":      ((12, 14, 18),  0.46, 0.035, 0.45, "obsidian_liner",  1.0, False),
}


def generate_crystal_pack(out: Path) -> dict:
    """Synthesize FPSGAME Magic Crystal Blue 2K PBR + Fracture Emissive pack."""
    sz = 1024  # Voronoi computed at 1024 then crisply upscaled + 2K micro-facet detail
    d1_a, edge_a, cid_a = periodic_voronoi_veins(42, seed=20261213, size=sz, warp_amp=0.042)
    d1_b, edge_b, cid_b = periodic_voronoi_veins(118, seed=20261219, size=sz, warp_amp=0.024)

    # Upsample Voronoi fields to 2048 with smooth cubic interpolation
    def up(arr: np.ndarray) -> np.ndarray:
        im = Image.fromarray(arr.astype(np.float32), mode="F").resize((N, N), Image.Resampling.BICUBIC)
        return np.asarray(im, dtype=np.float32)

    ea = np.maximum(0.0, up(edge_a))
    eb = np.maximum(0.0, up(edge_b))
    da = np.maximum(0.0, up(d1_a))

    # Cell-level facet tonal variation (deep sapphire planes vs medium cobalt planes)
    rng = np.random.default_rng(7711)
    lut_a = rng.uniform(0.0, 1.0, 42).astype(np.float32)
    lut_b = rng.uniform(0.0, 1.0, 118).astype(np.float32)
    cell_a = up(lut_a[cid_a])
    cell_b = up(lut_b[cid_b])

    # Internal cloudy caustic depth + razor-sharp electric ice-blue cleavage fractures
    caustic = 0.5 + 0.5 * np.tanh(0.85 * periodic_field(90.0, 90.0, 801) + 0.55 * periodic_field(28.0, 28.0, 802))
    micro_grain = periodic_field(3.0, 3.0, 803)

    # Primary & secondary razor-sharp ice-blue crystal cleavage veins (rich deep sapphire body, NEVER washed white!)
    vein_main = np.exp(-np.power(ea / 0.0052, 1.50))
    vein_halo = np.exp(-np.power(ea / 0.019, 1.35))
    vein_fine = np.exp(-np.power(eb / 0.0028, 1.55)) * (0.35 + 0.65 * caustic)
    vein_core = np.clip(vein_main * 1.05 + vein_fine * 0.45, 0.0, 1.0)

    # Pinpoint internal crystal glints
    sparkle_raw = periodic_field(2.2, 2.2, 809) * periodic_field(4.5, 4.5, 811)
    sparkle = np.clip((sparkle_raw - 1.65) / 1.8, 0.0, 1.0) ** 2.2

    # Deep Saturated Royal-Sapphire -> Midnight Cobalt -> Razor Ice-Blue Veins (matched to magic_crystal_ore & Concept A!)
    obsidian_blue = np.array([5.0, 16.0, 48.0], dtype=np.float32)
    royal_sapphire = np.array([12.0, 52.0, 134.0], dtype=np.float32)
    vivid_cobalt = np.array([28.0, 108.0, 212.0], dtype=np.float32)
    ice_vein = np.array([145.0, 224.0, 255.0], dtype=np.float32)

    facet_mix = np.clip(0.58 * cell_a + 0.24 * cell_b + 0.18 * caustic, 0.0, 1.0)
    depth_shade = np.clip(1.0 - da * 1.8, 0.12, 1.0)

    bc = (
        obsidian_blue[None, None, :] * (1.0 - facet_mix[:, :, None])
        + royal_sapphire[None, None, :] * facet_mix[:, :, None]
    )
    bc = bc * (0.62 + 0.48 * depth_shade[:, :, None]) + vivid_cobalt[None, None, :] * (vein_halo[:, :, None] * 0.36)
    bc = bc * (1.0 - vein_core[:, :, None] * 0.68) + ice_vein[None, None, :] * (vein_core[:, :, None] * 0.88 + sparkle[:, :, None] * 0.35)
    color = np.clip(np.rint(bc), 0, 255).astype(np.uint8)

    # Dedicated Emissive map: deep cobalt jewel depth + crisp glowing ice-blue cleavage lightning (0 white washout!)
    em = (
        np.array([4.0, 22.0, 74.0], dtype=np.float32)[None, None, :] * (0.28 + 0.72 * caustic[:, :, None])
        + np.array([18.0, 96.0, 215.0], dtype=np.float32)[None, None, :] * (vein_halo[:, :, None] * 0.68)
        + np.array([165.0, 235.0, 255.0], dtype=np.float32)[None, None, :] * (vein_core[:, :, None] * 1.05 + sparkle[:, :, None] * 0.55)
    )
    emissive = np.clip(np.rint(em), 0, 255).astype(np.uint8)

    # Faceted crystal height for crisp internal cleavage normal map
    h_crys = (
        0.55 * cell_a
        + 0.25 * cell_b
        - 0.42 * vein_main
        - 0.18 * vein_fine
        + 0.04 * micro_grain
    )
    nrm = normal_from_height(h_crys, 1.85)

    orm = np.zeros((N, N, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip((1.0 - 0.18 * vein_main) * 255.0, 180.0, 255.0)
    orm[:, :, 1] = np.clip((0.12 + 0.08 * (1.0 - facet_mix) + 0.05 * vein_main) * 255.0, 22.0, 72.0)  # glossy cut gemstone
    orm[:, :, 2] = np.clip(0.24 * 255.0, 0.0, 255.0)  # subtle dichroic crystal metallic sheen
    orm_u8 = np.rint(orm).astype(np.uint8)

    entry = {}
    for role, values in (("BaseColor", color), ("NormalGL", nrm), ("ORM", orm_u8), ("Emissive", emissive)):
        path = out / f"T_BF_Crystal_R6_{role}.png"
        write_png(path, values)
        entry[role] = str(path)
    entry.update(
        normal_scale_baked=1.0,
        normal_scale=1.0,
        surface="magic_crystal_blue",
        sha256={r: hashlib.sha256(Path(entry[r]).read_bytes()).hexdigest() for r in ("BaseColor", "NormalGL", "ORM", "Emissive")},
        mean_srgb_bytes=color.reshape(-1, 3).mean(0).round(2).tolist(),
        mean_roughness_metallic=(orm_u8[:, :, 1:].reshape(-1, 2).mean(0) / 255.0).round(4).tolist(),
    )
    return entry


def generate() -> dict:
    out = ART / "R6/Surface"
    out.mkdir(parents=True, exist_ok=True)
    slots = {}

    for name, (tint, rough, rvar, metal, kind, cvar, has_scratches) in METAL_FINISHES.items():
        h, low, nstr = build_metal_height(kind)
        scratch = np.zeros((N, N), dtype=np.float64)
        if has_scratches:
            # Restrained realistic micro-handling wear streaks (subtle, never noisy)
            s1 = periodic_field(140.0, 1.1, 701 + len(name))
            s2 = periodic_field(1.2, 110.0, 731 + len(name))
            scratch = np.clip((np.abs(s1) - 2.35) * 0.45, 0.0, 1.0) + np.clip((np.abs(s2) - 2.55) * 0.35, 0.0, 1.0)

        base_rgb = np.array(tint, dtype=np.float64)[None, None, :]
        delta = (low * cvar + h * 0.22 * cvar + scratch * 12.0)[:, :, None]
        color = np.clip(np.rint(base_rgb + delta), 0, 255).astype(np.uint8)

        orm = np.zeros((N, N, 3), dtype=np.float64)
        orm[:, :, 0] = np.clip((1.0 - 0.03 * np.maximum(0.0, -h)) * 255.0, 235.0, 255.0)
        orm[:, :, 1] = np.clip((rough + rvar * (0.55 * h + 0.45 * low) - scratch * 0.08) * 255.0, 38.0, 220.0)
        orm[:, :, 2] = np.clip((metal + scratch * 0.05) * 255.0, 0.0, 255.0)
        orm_u8 = np.rint(orm).astype(np.uint8)
        nrm = normal_from_height(h - scratch * 0.18, nstr * 0.14)

        entry = {}
        for role, values in (("BaseColor", color), ("NormalGL", nrm), ("ORM", orm_u8)):
            path = out / f"T_{name}_R6_{role}.png"
            write_png(path, values)
            entry[role] = str(path)
        entry.update(
            normal_scale_baked=1.0,
            normal_scale=1.0,
            surface=kind,
            sha256={r: hashlib.sha256(Path(entry[r]).read_bytes()).hexdigest() for r in ("BaseColor", "NormalGL", "ORM")},
            mean_srgb_bytes=color.reshape(-1, 3).mean(0).round(2).tolist(),
            mean_roughness_metallic=(orm_u8[:, :, 1:].reshape(-1, 2).mean(0) / 255.0).round(4).tolist(),
        )
        slots[name] = entry

    slots["BF_Crystal"] = generate_crystal_pack(out)

    meta = dict(
        finish_revision=FINISH_REVISION,
        slots=slots,
        materials=slots,
        basis="Plan A Magic-Crystal Cold-Steel Tactical R6: unified dark CNC titanium/billet + sapphire-cobalt anodized hardware + royal-sapphire magic crystal with ice-blue veins.",
        normal_usage="OpenGL; apply at 1.0.",
    )
    path = out / "finish-profile.json"
    tmp = path.with_name(path.name + "." + uuid4().hex)
    tmp.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)
    return meta


if __name__ == "__main__":
    res = generate()
    for k, v in res["slots"].items():
        print(f"{k:14s} sRGB={v['mean_srgb_bytes']} rough/met={v['mean_roughness_metallic']}")
