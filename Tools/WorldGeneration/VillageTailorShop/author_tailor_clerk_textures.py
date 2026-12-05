"""Generate R3 2K Haute-Couture Normandy PBR Textures (zero TC_Grayscale) for Tailor Shop Clerk (`SK_VillageTailorClerk`):
  - T_TC_IndigoHerringbone (2K BC/N, 1K ORM): Royal Normandy sapphire-indigo wool herringbone + real scanned fabric weave
  - T_TC_IndigoSkirtWool   (2K BC/N, 1K ORM): Pleated midnight-sapphire worsted wool + intricate antique-gold damask brocade hem
  - T_TC_IvoryBlouse       (2K BC/N, 1K ORM): French ivory cotton-silk batiste with fine vertical couture pintucks (ZERO dirty burlap!)
  - T_TC_GoldPiping        (1K BC/N, 512 ORM): Braided antique-gold silk-bullion piping cord for lapels, cuffs, collar & welts
  - T_TC_WalnutLeather     (2K BC/N, 1K ORM): Oiled cognac-walnut full-grain calfskin (from 2K AT_EbonyLeather) + saddle-stitching
  - T_TC_BootLeather       (2K BC/N, 1K ORM): Burnished espresso-walnut full-grain boot calfskin + waxed toe/heel sheen
  - T_TC_DarkTights        (1K BC/N, 512 ORM): Fine vertical rib-knit dark charcoal-indigo opaque silk-wool stockings
  - T_TC_MeasureTape       (1K BC/N, 512 ORM): Crisp ivory woven tailor tape with cm/mm graduations & selvage stitching
  - T_TC_Brass             (1K BC/N, 512 ORM): Chased antique filigree brass (from AT_AntiqueGold)
  - T_TC_SteelBlade        (512 BC/N/ORM): Honed dark forged shear steel
  - T_TC_SapphireGem       (512 BC/N/ORM): Deep royal sapphire cabochon enamel for throat cameo brooch
  - T_TC_SwatchClaret / SwatchSage (512): Rolled couture silk/wool sample swatches peeking from hip folio pouch
  - T_TC_MicroWeave_N / T_TC_LeatherGrain_N (512): Seamless high-frequency detail normals for UE 5.8 dual-scale shading

Outputs -> F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/Clerk/Textures/
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image

PROJECT = Path("D:/FPS3D/FPSGAME")
SHOP_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop\Textures")
AT_TEX = PROJECT / "SourceAssets/ArcaneTemplarSet20261202/Textures"
TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop\Clerk\Textures")


def _save_rgb(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGB").save(path, optimize=True)


def _load_rgb(path: Path, size: int) -> np.ndarray:
    im = Image.open(path).convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def _height_to_normal(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)
    gy = np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(h, dtype=np.float32)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx / ln * 0.5 + 0.5, ny / ln * 0.5 + 0.5, nz / ln * 0.5 + 0.5], axis=-1)


def _blend_normals(n1: np.ndarray, n2: np.ndarray, w2: float = 0.45) -> np.ndarray:
    """Reoriented normal detail blend in [0..1] RGB space."""
    v1 = n1 * 2.0 - 1.0
    v2 = (n2 * 2.0 - 1.0)
    v2[..., :2] *= w2
    v = np.stack([v1[..., 0] + v2[..., 0], v1[..., 1] + v2[..., 1], v1[..., 2] * np.maximum(0.2, v2[..., 2])], axis=-1)
    ln = np.sqrt(np.maximum(1e-8, np.sum(v * v, axis=-1, keepdims=True)))
    return np.clip((v / ln) * 0.5 + 0.5, 0.0, 1.0)


def _downsample(arr: np.ndarray, target: int) -> np.ndarray:
    im = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGB").resize((target, target), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def _make_detail_normals(size: int = 512) -> None:
    """Author crisp seamless micro-weave cloth normal & pebbled leather grain normal for UE 5.8 dual-scale shading."""
    rng = np.random.default_rng(20261209)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    # 1. Crisp warp/weft twill micro-weave (32x32 thread crossings per tile -> razor-sharp close-up!)
    u32 = x * 32.0 * np.pi * 2.0
    v32 = y * 32.0 * np.pi * 2.0
    warp = np.sin(u32) * (0.5 + 0.5 * np.cos(v32 * 0.5))
    weft = np.sin(v32) * (0.5 + 0.5 * np.cos(u32 * 0.5 + np.pi * 0.5))
    twill = np.sin((x + y) * 32.0 * np.pi * 2.0)
    h_w = 0.42 * warp + 0.42 * weft + 0.25 * twill + rng.normal(0.0, 0.04, (size, size)).astype(np.float32)
    _save_rgb(_height_to_normal(h_w, strength=1.65), TEX_DIR / "T_TC_MicroWeave_N.png")

    # 2. Fine calfskin pebble grain normal from AT_EbonyLeather
    eb_n = AT_TEX / "AT_EbonyLeather_NormalGL.png"
    if eb_n.exists():
        im = Image.open(eb_n).convert("RGB").crop((0, 0, 1024, 1024)).resize((size, size), Image.Resampling.LANCZOS)
        im.save(TEX_DIR / "T_TC_LeatherGrain_N.png", optimize=True)
    else:
        peb = np.sin(x * 190.0) * np.sin(y * 190.0) + 0.5 * np.cos((x - y) * 260.0) + rng.normal(0.0, 0.12, (size, size)).astype(np.float32)
        _save_rgb(_height_to_normal(peb, strength=1.5), TEX_DIR / "T_TC_LeatherGrain_N.png")


def _make_indigo_herringbone_2k(size: int = 2048) -> None:
    """2K Normandy Royal Sapphire-Indigo Herringbone Wool for cropped couture waistcoat.
    Calibrated value range [0.088..0.34] so rich chevron weave & tailoring seams shine in warm indoor lighting."""
    rng = np.random.default_rng(20261205)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)

    # Real scanned fabric weave modulation from TailorShop Indigo cloth
    scan_bc = _load_rgb(SHOP_TEX / "T_Tailor_FabricIndigo_BaseColor.png", size)
    scan_n = _load_rgb(SHOP_TEX / "T_Tailor_FabricIndigo_Normal.png", size)
    scan_lum = scan_bc[..., 0] * 0.299 + scan_bc[..., 1] * 0.587 + scan_bc[..., 2] * 0.114
    scan_mod = np.clip(scan_lum / max(1e-4, float(scan_lum.mean())), 0.72, 1.32)

    # 20 refined herringbone columns across UV tile with crisp alternating +/-45 deg twill ribs
    cols = 20.0
    col_idx = np.floor(x * cols)
    sign = np.where((col_idx % 2.0) < 1.0, 1.0, -1.0)
    u_local = (x * cols) % 1.0
    # Crisp crease line between alternating chevron columns
    col_seam = np.exp(-((np.minimum(u_local, 1.0 - u_local)) / 0.045) ** 2)
    rib_phase = (sign * u_local * 5.0 + y * cols * 5.0) * np.pi * 2.0
    chevron = 0.5 + 0.5 * np.sin(rib_phase)
    chevron_sharp = np.power(chevron, 0.85)
    # Fine wool yarn slub + subtle heathering
    yarn = (
        0.016 * np.sin(x * 960.0) * np.cos(y * 320.0)
        + 0.014 * np.sin(y * 960.0)
        + rng.normal(0.0, 0.009, (size, size)).astype(np.float32)
    )
    # Rich royal Normandy sapphire-indigo wool (bright enough to read unmistakably under ACES Filmic!)
    weft_dark = np.array([0.072, 0.106, 0.202], dtype=np.float32)
    warp_light = np.array([0.148, 0.204, 0.342], dtype=np.float32)
    heather = np.array([0.195, 0.242, 0.365], dtype=np.float32)
    col = weft_dark[None, None, :] * (1.0 - chevron_sharp[..., None]) + warp_light[None, None, :] * chevron_sharp[..., None]
    # Subtle woven sheen highlight on crest threads + real scanned fiber depth
    crest = np.clip((chevron_sharp - 0.72) / 0.28, 0.0, 1.0)[..., None]
    col = col * (0.78 + 0.22 * scan_mod[..., None]) + heather[None, None, :] * (0.14 * crest)
    col *= (1.0 - 0.16 * col_seam[..., None])
    col = np.clip(col + yarn[..., None], 0.035, 0.52)
    _save_rgb(col, TEX_DIR / "T_TC_IndigoHerringbone_BC.png")

    h = chevron_sharp * 0.58 - col_seam * 0.28 + yarn * 0.45
    n_proc = _height_to_normal(h, strength=2.8)
    n_final = _blend_normals(n_proc, scan_n, w2=0.38)
    _save_rgb(n_final, TEX_DIR / "T_TC_IndigoHerringbone_N.png")

    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = np.clip(0.76 + 0.20 * chevron_sharp - 0.16 * col_seam, 0.52, 0.98)
    orm[..., 1] = np.clip(0.82 + 0.10 * (1.0 - chevron_sharp) + 0.04 * col_seam, 0.76, 0.94)
    orm[..., 2] = 0.0
    _save_rgb(_downsample(orm, 1024), TEX_DIR / "T_TC_IndigoHerringbone_ORM.png")


def _make_indigo_skirt_brocade_2k(size: int = 2048) -> None:
    """2K Pleated Midnight-Sapphire Worsted Wool Skirt with Opulent Antique-Gold Botanical Brocade Hem Band.
    Single RobeSkirt texture so Chaos Cloth moves skirt + brocade border in 100% lockstep!"""
    rng = np.random.default_rng(20261206)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)

    scan_bc = _load_rgb(SHOP_TEX / "T_Tailor_FabricIndigo_BaseColor.png", size)
    scan_n = _load_rgb(SHOP_TEX / "T_Tailor_FabricIndigo_Normal.png", size)
    scan_lum = scan_bc[..., 0] * 0.299 + scan_bc[..., 1] * 0.587 + scan_bc[..., 2] * 0.114
    scan_mod = np.clip(scan_lum / max(1e-4, float(scan_lum.mean())), 0.74, 1.30)

    # Fine diagonal worsted wool twill
    twill = 0.5 + 0.5 * np.sin((x * 160.0 + y * 160.0) * np.pi * 2.0)
    micro = 0.012 * np.sin(x * 780.0) + rng.normal(0.0, 0.008, (size, size)).astype(np.float32)

    # 20 tailored vertical knife pleats matching the 3D pleated skirt mesh!
    pleat_cos = np.cos(x * np.pi * 40.0)
    pleat = 0.5 + 0.5 * pleat_cos
    # Stronger AO crease in the narrow pleat trough, crisp sunlit ridge along pleat crest
    pleat_trough = np.power(1.0 - pleat, 1.65)
    # Gentle upper-waist shadow darkening under the walnut leather belt (v in [0..0.14])
    waist_ao = 0.78 + 0.22 * np.clip(y / 0.14, 0.0, 1.0)

    wool_dark = np.array([0.064, 0.095, 0.184], dtype=np.float32)
    wool_mid = np.array([0.126, 0.174, 0.302], dtype=np.float32)
    col = wool_dark[None, None, :] * (0.42 + 0.58 * (1.0 - twill[..., None])) + wool_mid[None, None, :] * (0.58 * twill[..., None])
    col = col * (0.80 + 0.20 * scan_mod[..., None]) * (0.80 + 0.26 * pleat[..., None]) * waist_ao[..., None] + micro[..., None]

    # === OPULENT ANTIQUE-GOLD BOTANICAL DAMASK & VINE BROCADE HEM BAND (y in [0.888, 0.998]) ===
    # Real metallic gold thread grain from ArcaneTemplar AT_GoldBrocade
    gold_src = _load_rgb(AT_TEX / "AT_GoldBrocade_BaseColor.png", 1024)
    gold_tile = np.tile(gold_src, (2, 2, 1))[:size, :size]
    gold_lum = gold_tile[..., 0] * 0.299 + gold_tile[..., 1] * 0.587 + gold_tile[..., 2] * 0.114
    gold_grain = np.clip(gold_lum / max(1e-4, float(gold_lum.mean())), 0.72, 1.28)

    # Slightly deeper velvet-indigo backing band behind the embroidery (y in [0.900, 0.986])
    band_mask = np.clip((y - 0.898) / 0.004, 0.0, 1.0) * np.clip((0.988 - y) / 0.004, 0.0, 1.0)
    col = col * (1.0 - 0.28 * band_mask[..., None])

    # 1. Delicate upper dotted bead-stitch line (y = 0.892)
    bead = np.exp(-((y - 0.892) / 0.0022) ** 2) * np.clip(np.sin(x * np.pi * 240.0) * 1.4, 0.0, 1.0)
    # 2. Double raised antique-gold framing cord piping (y = 0.904 and y = 0.980)
    cord_top = np.exp(-((y - 0.905) / 0.0036) ** 2)
    cord_bot = np.exp(-((y - 0.980) / 0.0038) ** 2)
    cord_twist = 0.82 + 0.18 * np.sin((x * 380.0 + y * 90.0) * np.pi)
    # 3. Bottom edge satin-gold grosgrain hem binding (y in [0.986, 0.998])
    hem_bind = np.clip((y - 0.985) / 0.003, 0.0, 1.0) * np.clip((0.999 - y) / 0.002, 0.0, 1.0)
    # 4. Intricate botanical Normandy vine-scroll, alternating pointed laurel leaves & diamond fleurs (y in [0.912, 0.974])
    n_rep = 20.0
    u_r = (x * n_rep) % 1.0
    cy_band = 0.943
    vine_y = cy_band + 0.0155 * np.sin(x * np.pi * 2.0 * n_rep)
    vine = np.exp(-((y - vine_y) / 0.0032) ** 2) * band_mask
    # Secondary delicate counter-scroll filament
    vine2_y = cy_band - 0.0135 * np.sin(x * np.pi * 2.0 * n_rep)
    vine2 = 0.72 * np.exp(-((y - vine2_y) / 0.0020) ** 2) * band_mask
    # Alternating tapered laurel leaves tucked into scroll waves
    half_idx = np.floor(x * n_rep * 2.0)
    side = np.where((half_idx % 2.0) < 1.0, 1.0, -1.0)
    lu = ((x * n_rep * 2.0) % 1.0 - 0.5) * 2.0
    leaf_cy = cy_band - side * 0.0115
    ldx = lu * 1.15
    ldy = (y - leaf_cy) / 0.0115
    leaf_r2 = ldx * ldx + ldy * ldy
    leaf = np.clip((0.46 - leaf_r2) / 0.10, 0.0, 1.0) * band_mask
    # Crisp central fleur diamond medallion at every scroll crossing (u_r ~ 0.0 or 0.5)
    du_cross = np.minimum(np.abs(u_r - 0.5), np.minimum(u_r, 1.0 - u_r))
    fleur = np.clip(1.0 - (du_cross / 0.095 + np.abs(y - cy_band) / 0.015), 0.0, 1.0)
    fleur = np.clip(fleur * 2.2, 0.0, 1.0) * band_mask

    emb_mask = np.clip(np.maximum.reduce([bead * 0.85, cord_top, cord_bot, hem_bind, vine, vine2, leaf * 0.92, fleur]), 0.0, 1.0)
    # Warm champagne antique-gold bullion thread (reads rich metallic-satin without cartoon neon yellow!)
    gold_col = np.array([0.64, 0.51, 0.25], dtype=np.float32)[None, None, :] * gold_grain[..., None] * cord_twist[..., None]
    col = col * (1.0 - emb_mask[..., None]) + gold_col * emb_mask[..., None]
    col = np.clip(col, 0.032, 0.85)
    _save_rgb(col, TEX_DIR / "T_TC_IndigoSkirtWool_BC.png")

    h = (
        twill * (1.0 - emb_mask) * 0.28
        + pleat * 0.38
        + emb_mask * (0.85 * cord_twist)
        + micro * 0.30
    )
    n_proc = _height_to_normal(h, strength=2.6)
    n_final = _blend_normals(n_proc, scan_n, w2=0.35)
    _save_rgb(n_final, TEX_DIR / "T_TC_IndigoSkirtWool_N.png")

    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = np.clip(0.94 - 0.28 * pleat_trough - 0.12 * (1.0 - waist_ao) - 0.08 * emb_mask, 0.55, 0.98)
    orm[..., 1] = np.clip(0.86 * (1.0 - emb_mask) + 0.40 * emb_mask + 0.05 * (1.0 - twill), 0.34, 0.95)
    orm[..., 2] = np.clip(0.42 * emb_mask, 0.0, 0.50)
    _save_rgb(_downsample(orm, 1024), TEX_DIR / "T_TC_IndigoSkirtWool_ORM.png")


def _make_ivory_batiste_blouse_2k(size: int = 2048) -> None:
    """2K Bespoke French Ivory Cotton-Silk Batiste Blouse with fine vertical couture pintucks & delicate weave.
    Replaces dirty Blacksmith burlap completely!"""
    rng = np.random.default_rng(20261207)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)

    # Blend ultra-fine linen weave from TailorShop FabricLinen (clean, no soot!)
    lin_bc = _load_rgb(SHOP_TEX / "T_Tailor_FabricLinen_BaseColor.png", size)
    lin_n = _load_rgb(SHOP_TEX / "T_Tailor_FabricLinen_Normal.png", size)
    lin_lum = lin_bc[..., 0] * 0.299 + lin_bc[..., 1] * 0.587 + lin_bc[..., 2] * 0.114
    lin_mod = np.clip(lin_lum / max(1e-4, float(lin_lum.mean())), 0.88, 1.12)

    # Fine lustrous cotton-silk batiste crossweave (fine crisp warp/weft)
    warp = 0.5 + 0.5 * np.sin(x * 420.0 * np.pi)
    weft = 0.5 + 0.5 * np.sin(y * 420.0 * np.pi)
    batiste = 0.5 * warp + 0.5 * weft

    # Delicate couture vertical pintuck ribs (16 fine pressed pleats across tile with micro needle-stitching!)
    n_tucks = 16.0
    tu = (x * n_tucks) % 1.0
    # Crisp folded pintuck ridge centered at tu = 0.5 with soft shadowed crease on either side
    tuck_ridge = np.exp(-((tu - 0.50) / 0.11) ** 2)
    tuck_groove = np.exp(-((tu - 0.36) / 0.045) ** 2) + np.exp(-((tu - 0.64) / 0.045) ** 2)
    # Tiny silk-thread topstitch dots running vertically along each pintuck edge
    stitch_dot = (np.exp(-((tu - 0.38) / 0.018) ** 2) + np.exp(-((tu - 0.62) / 0.018) ** 2)) * (0.5 + 0.5 * np.sin(y * 320.0 * np.pi))

    micro = rng.normal(0.0, 0.005, (size, size)).astype(np.float32)
    base = np.array([0.755, 0.722, 0.662], dtype=np.float32)[None, None, :]
    col = base * (0.93 + 0.07 * lin_mod[..., None]) * (0.97 + 0.04 * batiste[..., None])
    col *= (1.0 + 0.045 * tuck_ridge[..., None] - 0.095 * tuck_groove[..., None] - 0.04 * stitch_dot[..., None])
    col = np.clip(col + micro[..., None], 0.42, 0.88)
    _save_rgb(col, TEX_DIR / "T_TC_IvoryBlouse_BC.png")

    h = tuck_ridge * 0.52 - tuck_groove * 0.35 + stitch_dot * 0.12 + batiste * 0.12 + micro * 0.25
    n_proc = _height_to_normal(h, strength=2.2)
    n_final = _blend_normals(n_proc, lin_n, w2=0.28)
    _save_rgb(n_final, TEX_DIR / "T_TC_IvoryBlouse_N.png")

    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = np.clip(0.95 - 0.22 * tuck_groove - 0.05 * stitch_dot, 0.68, 0.99)
    orm[..., 1] = np.clip(0.76 - 0.06 * tuck_ridge + 0.08 * tuck_groove, 0.66, 0.88)
    orm[..., 2] = 0.0
    _save_rgb(_downsample(orm, 1024), TEX_DIR / "T_TC_IvoryBlouse_ORM.png")


def _make_gold_piping_1k(size: int = 1024) -> None:
    """1K Braided antique-gold silk-bullion piping cord for 3D waistcoat lapels, cuffs, pocket welts & collar trim."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    gold_src = _load_rgb(AT_TEX / "AT_GoldBrocade_BaseColor.png", size)
    gold_n = _load_rgb(AT_TEX / "AT_GoldBrocade_NormalGL.png", size)
    g_lum = gold_src[..., 0] * 0.299 + gold_src[..., 1] * 0.587 + gold_src[..., 2] * 0.114
    g_mod = np.clip(g_lum / max(1e-4, float(g_lum.mean())), 0.72, 1.28)

    # Diagonal braided gold cord twist
    braid = 0.5 + 0.5 * np.sin((x * 96.0 + y * 24.0) * np.pi * 2.0)
    center_sheen = np.exp(-((y - 0.5) / 0.42) ** 4)
    base = np.array([0.62, 0.49, 0.24], dtype=np.float32)[None, None, :]
    col = np.clip(base * g_mod[..., None] * (0.82 + 0.18 * braid[..., None]) * (0.88 + 0.14 * center_sheen[..., None]), 0.14, 0.86)
    _save_rgb(col, TEX_DIR / "T_TC_GoldPiping_BC.png")

    h = braid * 0.45 + center_sheen * 0.35
    n_final = _blend_normals(_height_to_normal(h, strength=2.2), gold_n, w2=0.35)
    _save_rgb(n_final, TEX_DIR / "T_TC_GoldPiping_N.png")

    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = np.clip(0.84 + 0.14 * braid, 0.68, 0.98)
    orm[..., 1] = np.clip(0.42 + 0.14 * (1.0 - braid), 0.34, 0.62)
    orm[..., 2] = 0.42
    _save_rgb(_downsample(orm, 512), TEX_DIR / "T_TC_GoldPiping_ORM.png")


def _make_fullgrain_leather_2k(
    slot: str,
    target_rgb: tuple[float, float, float],
    rough_range: tuple[float, float],
    with_border_stitch: bool = True,
    size: int = 2048,
) -> None:
    """2K Full-grain oiled calfskin from AT_EbonyLeather with optional waxed border & crisp saddle-stitching."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    eb_bc = _load_rgb(AT_TEX / "AT_EbonyLeather_BaseColor.png", size)
    eb_n = _load_rgb(AT_TEX / "AT_EbonyLeather_NormalGL.png", size)
    eb_orm = _load_rgb(AT_TEX / "AT_EbonyLeather_ORM.png", size)

    lum = eb_bc[..., 0] * 0.299 + eb_bc[..., 1] * 0.587 + eb_bc[..., 2] * 0.114
    med = max(1e-4, float(np.median(lum)))
    detail = np.clip(1.0 + (lum / med - 1.0) * 1.25, 0.58, 1.42)
    tint = np.array(target_rgb, dtype=np.float32)[None, None, :]
    col = tint * detail[..., None]

    stitch_h = np.zeros((size, size), dtype=np.float32)
    stitch_ao = np.ones((size, size), dtype=np.float32)
    if with_border_stitch:
        # Waxed darkened burnished edges along y in [0..0.09] and [0.91..1.0]
        edge_burn = np.clip((0.11 - np.minimum(y, 1.0 - y)) / 0.11, 0.0, 1.0)
        col *= (1.0 - 0.34 * edge_burn[..., None])
        # Recessed creaser groove at y = 0.14 and y = 0.86
        groove = np.exp(-((y - 0.14) / 0.010) ** 2) + np.exp(-((y - 0.86) / 0.010) ** 2)
        # Warm cream-tan waxed saddle-stitching dashes inside grooves
        dash = np.clip(np.sin(x * np.pi * 120.0) * 2.2 - 0.35, 0.0, 1.0)
        stitch = (np.exp(-((y - 0.14) / 0.007) ** 2) + np.exp(-((y - 0.86) / 0.007) ** 2)) * dash
        thread_col = np.array([0.62, 0.51, 0.36], dtype=np.float32)[None, None, :]
        col = col * (1.0 - 0.30 * groove[..., None])
        col = col * (1.0 - 0.88 * stitch[..., None]) + thread_col * (0.88 * stitch[..., None])
        stitch_h = stitch * 0.65 - groove * 0.35
        stitch_ao = np.clip(1.0 - 0.35 * groove + 0.12 * stitch, 0.60, 1.0)

    _save_rgb(np.clip(col, 0.02, 0.88), TEX_DIR / f"T_TC_{slot}_BC.png")
    if with_border_stitch:
        n_st = _height_to_normal(stitch_h, strength=2.4)
        _save_rgb(_blend_normals(eb_n, n_st, w2=0.75), TEX_DIR / f"T_TC_{slot}_N.png")
    else:
        _save_rgb(eb_n, TEX_DIR / f"T_TC_{slot}_N.png")

    r_lo, r_hi = rough_range
    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = np.clip(eb_orm[..., 0] * stitch_ao, 0.50, 0.98)
    r_base = eb_orm[..., 1]
    r_norm = (r_base - r_base.min()) / max(1e-4, float(r_base.max() - r_base.min()))
    orm[..., 1] = np.clip(r_lo + (r_hi - r_lo) * r_norm, r_lo, r_hi)
    orm[..., 2] = 0.0
    _save_rgb(_downsample(orm, 1024), TEX_DIR / f"T_TC_{slot}_ORM.png")


def _make_ribbed_tights_1k(size: int = 1024) -> None:
    """1K Fine vertical rib-knit dark indigo-charcoal opaque silk-wool stockings."""
    rng = np.random.default_rng(7421)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    rib = 0.5 + 0.5 * np.sin(x * np.pi * 128.0)
    knit = 0.5 + 0.5 * np.sin(y * np.pi * 256.0 + np.sin(x * np.pi * 128.0) * 0.6)
    noise = rng.normal(0.0, 0.005, (size, size)).astype(np.float32)
    base = np.array([0.078, 0.080, 0.104], dtype=np.float32)[None, None, :]
    col = np.clip(base * (0.86 + 0.22 * rib[..., None] + 0.06 * knit[..., None]) + noise[..., None], 0.03, 0.26)
    _save_rgb(col, TEX_DIR / "T_TC_DarkTights_BC.png")
    _save_rgb(_height_to_normal(rib * 0.45 + knit * 0.20, strength=1.8), TEX_DIR / "T_TC_DarkTights_N.png")
    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = np.clip(0.84 + 0.14 * rib, 0.72, 0.98)
    orm[..., 1] = np.clip(0.78 + 0.10 * (1.0 - rib), 0.72, 0.90)
    orm[..., 2] = 0.0
    _save_rgb(_downsample(orm, 512), TEX_DIR / "T_TC_DarkTights_ORM.png")


def _make_measure_tape_1k(size: int = 1024) -> None:
    """1K Crisp ivory woven tailor's measuring tape with dark charcoal cm/mm ticks & selvage weave."""
    rng = np.random.default_rng(9104)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    weave = 0.014 * np.sin(x * 320.0) + 0.014 * np.sin(y * 320.0) + rng.normal(0.0, 0.007, (size, size)).astype(np.float32)
    base = np.array([0.78, 0.74, 0.64], dtype=np.float32)[None, None, :] + weave[..., None]
    border = (np.abs(x - 0.05) < 0.015) | (np.abs(x - 0.95) < 0.015)
    v_major = (y * 20.0) % 1.0
    v_half = (y * 40.0) % 1.0
    v_minor = (y * 100.0) % 1.0
    tick_maj = (np.minimum(v_major, 1.0 - v_major) < 0.065) & ((x < 0.36) | (x > 0.64))
    tick_hlf = (np.minimum(v_half, 1.0 - v_half) < 0.075) & ((x < 0.26) | (x > 0.74))
    tick_min = (np.minimum(v_minor, 1.0 - v_minor) < 0.11) & ((x < 0.17) | (x > 0.83))
    ink = np.clip((border | tick_maj | tick_hlf | tick_min).astype(np.float32), 0.0, 1.0)
    ink_col = np.array([0.12, 0.11, 0.10], dtype=np.float32)[None, None, :]
    col = np.clip(base * (1.0 - 0.85 * ink[..., None]) + ink_col * (0.85 * ink[..., None]), 0.05, 0.88)
    _save_rgb(col, TEX_DIR / "T_TC_MeasureTape_BC.png")
    _save_rgb(_height_to_normal(weave * 0.6 + border.astype(np.float32) * 0.15, strength=1.5), TEX_DIR / "T_TC_MeasureTape_N.png")
    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = 0.95
    orm[..., 1] = 0.80
    orm[..., 2] = 0.0
    _save_rgb(_downsample(orm, 512), TEX_DIR / "T_TC_MeasureTape_ORM.png")


def _make_chased_brass_1k(size: int = 1024) -> None:
    """1K Chased antique filigree brass derived from AT_AntiqueGold."""
    bc = _load_rgb(AT_TEX / "AT_AntiqueGold_BaseColor.png", size)
    nm = _load_rgb(AT_TEX / "AT_AntiqueGold_NormalGL.png", size)
    orm = _load_rgb(AT_TEX / "AT_AntiqueGold_ORM.png", size)
    # Warm rich chased Normandy antique brass
    col = np.clip(bc * np.array([1.08, 1.02, 0.88], dtype=np.float32)[None, None, :], 0.08, 0.90)
    _save_rgb(col, TEX_DIR / "T_TC_Brass_BC.png")
    _save_rgb(nm, TEX_DIR / "T_TC_Brass_N.png")
    orm[..., 1] = np.clip(orm[..., 1] * 0.92, 0.26, 0.48)
    orm[..., 2] = np.clip(np.maximum(orm[..., 2], 0.86), 0.82, 0.95)
    _save_rgb(_downsample(orm, 512), TEX_DIR / "T_TC_Brass_ORM.png")


def _make_steel_and_gem(size: int = 512) -> None:
    rng = np.random.default_rng(4242)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    # Honed dark forged tailor shear steel
    brush = 0.022 * np.sin(x * 220.0) + rng.normal(0.0, 0.010, (size, size)).astype(np.float32)
    col = np.clip(np.array([0.52, 0.55, 0.60], dtype=np.float32)[None, None, :] + brush[..., None], 0.08, 0.92)
    _save_rgb(col, TEX_DIR / "T_TC_SteelBlade_BC.png")
    _save_rgb(_height_to_normal(brush, strength=1.2), TEX_DIR / "T_TC_SteelBlade_N.png")
    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = 0.96
    orm[..., 1] = np.clip(0.28 + brush * 0.8, 0.18, 0.42)
    orm[..., 2] = 0.92
    _save_rgb(orm, TEX_DIR / "T_TC_SteelBlade_ORM.png")

    # Deep royal Normandy sapphire cabochon gem for throat cameo brooch
    r = np.hypot(x - 0.5, y - 0.5) * 2.0
    dome = np.clip(1.0 - r * r, 0.0, 1.0)
    gcol = (
        np.array([0.025, 0.055, 0.175], dtype=np.float32)[None, None, :] * (1.0 - dome[..., None])
        + np.array([0.075, 0.165, 0.440], dtype=np.float32)[None, None, :] * dome[..., None]
    )
    _save_rgb(np.clip(gcol, 0.02, 0.85), TEX_DIR / "T_TC_SapphireGem_BC.png")
    _save_rgb(_height_to_normal(dome * 0.2, strength=0.6), TEX_DIR / "T_TC_SapphireGem_N.png")
    gorm = np.zeros((size, size, 3), dtype=np.float32)
    gorm[..., 0] = 0.98
    gorm[..., 1] = 0.12
    gorm[..., 2] = 0.05
    _save_rgb(gorm, TEX_DIR / "T_TC_SapphireGem_ORM.png")


def _make_swatch_fabrics(size: int = 512) -> None:
    """Rich Normandy Claret Velvet & Sage Wool rolled fabric samples peeking from hip swatch pouch."""
    for slot, src_prefix in (("SwatchClaret", "T_Tailor_FabricClaret"), ("SwatchSage", "T_Tailor_FabricSage")):
        bc = _load_rgb(SHOP_TEX / f"{src_prefix}_BaseColor.png", size)
        nm = _load_rgb(SHOP_TEX / f"{src_prefix}_Normal.png", size)
        orm = _load_rgb(SHOP_TEX / f"{src_prefix}_ORM.png", size)
        _save_rgb(np.clip(bc * 1.15, 0.03, 0.85), TEX_DIR / f"T_TC_{slot}_BC.png")
        _save_rgb(nm, TEX_DIR / f"T_TC_{slot}_N.png")
        orm[..., 1] = np.clip(orm[..., 1], 0.78, 0.94)
        orm[..., 2] = 0.0
        _save_rgb(orm, TEX_DIR / f"T_TC_{slot}_ORM.png")


def main() -> None:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    _make_detail_normals(512)
    _make_indigo_herringbone_2k(2048)
    _make_indigo_skirt_brocade_2k(2048)
    _make_ivory_batiste_blouse_2k(2048)
    _make_gold_piping_1k(1024)
    _make_fullgrain_leather_2k("WalnutLeather", (0.275, 0.165, 0.098), (0.44, 0.72), with_border_stitch=True, size=2048)
    _make_fullgrain_leather_2k("BootLeather", (0.178, 0.108, 0.070), (0.38, 0.68), with_border_stitch=False, size=2048)
    _make_ribbed_tights_1k(1024)
    _make_measure_tape_1k(1024)
    _make_chased_brass_1k(1024)
    _make_steel_and_gem(512)
    _make_swatch_fabrics(512)
    print(f"TAILOR_CLERK_TEXTURES_R3_2K_OK -> {TEX_DIR} ({len(list(TEX_DIR.glob('*.png')))} PNGs)")


if __name__ == "__main__":
    main()
