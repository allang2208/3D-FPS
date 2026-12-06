"""Author exact 2K Crimson Red Eye Emissive Mask (`T_SupportBeamBrute_Body_Emissive.png`)
and subtle orbital shadow contrast for SupportBeamBrute using 3D UV position bake (`brute_uv_pos.npz`).

Verified 3D socket centers from ortho face grid:
  - Right Eye (viewer left):  X = -4.20 cm, Z = 200.25 cm, Y < -16.0 cm
  - Left  Eye (viewer right): X = +4.20 cm, Z = 200.25 cm, Y < -16.0 cm
Generates:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SupportBeamBrute/BlenderMaster/Textures/T_SupportBeamBrute_Body_Emissive.png
  - Updates T_SupportBeamBrute_Body_BC.png with dark bruised orbital sockets & crimson eyeball tint (preserves rest of body 100%)
  - Diagnostic preview: F:/FPSGAMEData/ArtReviews/SupportBeamBrute/V5_20261206/face_red_eyes_preview.png
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute")
BAKE_NPZ = SRC / "BlenderMaster" / "TextureBake" / "brute_uv_pos.npz"
TEX_DIR = SRC / "BlenderMaster" / "Textures"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\SupportBeamBrute\V5_20261206")
REV_DIR.mkdir(parents=True, exist_ok=True)


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def dilate_mask(arr: np.ndarray, valid: np.ndarray, max_px: int = 16) -> np.ndarray:
    dist, idx = distance_transform_edt(~valid, return_indices=True)
    filled = arr[idx[0], idx[1]]
    out = np.where(valid | (dist <= max_px), filled, 0.0)
    return out.astype(np.float32)


def main() -> None:
    d = np.load(BAKE_NPZ)
    px = d["x"].astype(np.float32)
    py = d["y"].astype(np.float32)
    pz = d["z"].astype(np.float32)
    valid = (px > -95.0) & (py > -55.0)

    # Dilate 3D positions slightly so UV borders stay seamless
    dist_v, idx_v = distance_transform_edt(~valid, return_indices=True)
    px_d = np.where(valid, px, px[idx_v[0], idx_v[1]])
    py_d = np.where(valid, py, py[idx_v[0], idx_v[1]])
    pz_d = np.where(valid, pz, pz[idx_v[0], idx_v[1]])

    # Front-face gate (strictly inside recessed eye sockets under scowling brow ridge!)
    front_gate = smoothstep(-15.5, -17.8, py_d)

    # Exact symmetric almond eye sockets centered at |X|=4.20 cm, Z=200.25 cm
    # Slight menacing inward slant (inner corner slightly lower than outer corner!)
    ax = np.abs(px_d)
    eye_cx = 4.25
    eye_cz = 200.25 + (ax - eye_cx) * 0.14  # fierce angry downward brow slant!

    dx = (ax - eye_cx) / 1.60  # ~3.2 cm wide almond aperture
    dz = (pz_d - eye_cz) / 0.72  # ~1.44 cm tall almond slit
    r_almond = np.sqrt(dx * dx + dz * dz)

    # Hot glowing iris/pupil core (centered at |X|=4.15, Z=200.25) + smooth almond sclera glow
    dx_core = (ax - 4.15) / 0.92
    dz_core = (pz_d - 200.25) / 0.56
    r_core = np.sqrt(dx_core * dx_core + dz_core * dz_core)

    eye_core = np.clip(1.0 - smoothstep(0.35, 1.05, r_core), 0.0, 1.0)
    eye_slit = np.clip(1.0 - smoothstep(0.55, 1.08, r_almond), 0.0, 1.0)
    emissive = np.clip((eye_core * 0.65 + eye_slit * 0.55), 0.0, 1.0) * front_gate
    emissive = np.clip(gaussian_filter(emissive, sigma=1.15), 0.0, 1.0)

    # Cleanly zero out tiny numerical dust outside the head region
    head_box = (ax > 1.8) & (ax < 7.2) & (pz_d > 198.0) & (pz_d < 202.8) & (py_d < -15.0)
    emissive = np.where(head_box, emissive, 0.0)
    emissive_dil = dilate_mask(emissive, valid, max_px=12)

    em_path = TEX_DIR / "T_SupportBeamBrute_Body_Emissive.png"
    Image.fromarray((np.clip(emissive_dil, 0.0, 1.0) * 255.0).astype(np.uint8), mode="L").save(em_path)

    # Subtle BC enhancement: tint eyeballs crimson-red and deepen dark orbital crease around the eyes ONLY
    # (Back up pristine BC once so re-runs stay idempotent!)
    bc_path = TEX_DIR / "T_SupportBeamBrute_Body_BC.png"
    bc_bak = TEX_DIR / "T_SupportBeamBrute_Body_BC_pre_redeye.png"
    if not bc_bak.exists():
        Image.open(bc_path).save(bc_bak)
    bc = np.asarray(Image.open(bc_bak).convert("RGB"), dtype=np.float32) / 255.0

    # Deepen immediate dark socket rim around the glowing eye slits for dramatic contrast
    r_rim = np.sqrt(((ax - 4.25) / 2.65) ** 2 + ((pz_d - 200.25) / 1.35) ** 2)
    socket_shadow = np.clip(1.0 - smoothstep(0.55, 1.15, r_rim), 0.0, 1.0) * front_gate * (1.0 - emissive)
    bc_mod = bc * (1.0 - 0.52 * socket_shadow[..., None])
    # Paint eyeballs themselves vivid blood-red even under diffuse lighting
    red_albedo = np.array([0.85, 0.06, 0.02], dtype=np.float32)
    bc_mod = bc_mod * (1.0 - emissive[..., None]) + red_albedo[None, None, :] * emissive[..., None]
    Image.fromarray((np.clip(bc_mod, 0.0, 1.0) * 255.0).astype(np.uint8)).save(bc_path)

    # Render front orthographic face preview showing the exact red-eye glow placement!
    W, H = 480, 520
    mask = valid & (px >= -12) & (px <= 12) & (pz >= 186) & (pz <= 212) & (py < -8.0)
    ix = np.clip(((px[mask] + 12.0) * 20.0).astype(np.int32), 0, W - 1)
    iz = np.clip(((212.0 - pz[mask]) * 20.0).astype(np.int32), 0, H - 1)
    yv = py[mask]
    cc = bc_mod[mask]
    em = emissive[mask]
    # Simulate emissive bloom overlay
    lit = np.clip(cc + np.stack([em * 1.4, em * 0.14, em * 0.04], axis=-1), 0.0, 1.0)

    img_lit = np.zeros((H, W, 3), dtype=np.float32)
    img_em = np.zeros((H, W, 3), dtype=np.float32)
    order = np.argsort(-yv)
    for k in order:
        u, v = ix[k], iz[k]
        img_lit[v, u] = lit[k]
        e = em[k]
        img_em[v, u] = (e, e * 0.12, e * 0.04)

    # Fill sparse ortho scatter with 2px blur-like max/fill just for readability
    from scipy.ndimage import maximum_filter
    for ch in range(3):
        img_lit[..., ch] = maximum_filter(img_lit[..., ch], size=2)
        img_em[..., ch] = maximum_filter(img_em[..., ch], size=2)

    combo = np.concatenate([(img_lit * 255).astype(np.uint8), (img_em * 255).astype(np.uint8)], axis=1)
    prev_p = REV_DIR / "face_red_eyes_preview.png"
    Image.fromarray(combo).save(prev_p)

    nz = int((emissive > 0.1).sum())
    print(f"[RED_EYES_OK] Emissive nonzero texels={nz}, saved {em_path} & preview {prev_p}", flush=True)


if __name__ == "__main__":
    main()
