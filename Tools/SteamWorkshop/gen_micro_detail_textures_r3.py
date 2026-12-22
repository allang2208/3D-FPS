"""Synthesize 2 Zero-Seam / Zero-Grid 2048x2048 Real-Photo Micro-Detail PBR Sets for SteamWorkshop-R3:
  1. T_SW_MineralGrit_{BC,N,ORM}.png
     - Built from genuine mortar-free granite interiors of T_SW_V32_Plinth_{BC,N,ORM}.png via
       toroidal multi-patch stochastic hex/overlap quilting + histogram/mean equalization.
     - 100% real mineral cleavage & crystalline kiln pores, 0% mortar lines or block grids!
  2. T_SW_RustCrust_{BC,N,ORM}.png
     - Built from genuine hammered/pitted T_SW_ForgeIron_{BC,N,ORM}.png + multi-octave periodic
       flaking iron-oxide crust & porous pitting (ZERO corrugated roof stripes!).
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image

TEX_DIR = Path("F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")
RES = 2048


def periodic_fbm(res: int, freqs: list[tuple[int, float]], seed: int) -> np.ndarray:
    """Fast 100% tileable multi-octave value/Fourier noise on [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    w_sum = 0.0
    yy = np.linspace(0.0, 1.0, res, endpoint=False, dtype=np.float32)
    xx = np.linspace(0.0, 1.0, res, endpoint=False, dtype=np.float32)
    for freq, amp in freqs:
        grid = rng.uniform(0.0, 1.0, size=(freq, freq)).astype(np.float32)
        gy = yy * freq
        gx = xx * freq
        y0 = np.floor(gy).astype(np.int32) % freq
        x0 = np.floor(gx).astype(np.int32) % freq
        y1 = (y0 + 1) % freq
        x1 = (x0 + 1) % freq
        ty = gy - np.floor(gy)
        tx = gx - np.floor(gx)
        # Quintic smoothstep for zero grid creases
        sy = ty * ty * ty * (ty * (ty * 6.0 - 15.0) + 10.0)
        sx = tx * tx * tx * (tx * (tx * 6.0 - 15.0) + 10.0)
        v00 = grid[np.ix_(y0, x0)]
        v10 = grid[np.ix_(y0, x1)]
        v01 = grid[np.ix_(y1, x0)]
        v11 = grid[np.ix_(y1, x1)]
        top = v00 * (1.0 - sx)[None, :] + v10 * sx[None, :]
        bot = v01 * (1.0 - sx)[None, :] + v11 * sx[None, :]
        val = top * (1.0 - sy)[:, None] + bot * sy[:, None]
        acc += val * amp
        w_sum += amp
    return (acc / max(w_sum, 1e-6)).astype(np.float32)


def height_to_dx_normal(h: np.ndarray, strength: float = 2.6) -> np.ndarray:
    """Toroidal multi-scale Scharr height -> DirectX (-Y) tangent normal in [0, 1]."""
    def scharr_grad(arr: np.ndarray):
        # Toroidal roll (100% seamless!)
        l = np.roll(arr, 1, axis=1); r = np.roll(arr, -1, axis=1)
        u = np.roll(arr, 1, axis=0); d = np.roll(arr, -1, axis=0)
        ul = np.roll(u, 1, axis=1); ur = np.roll(u, -1, axis=1)
        dl = np.roll(d, 1, axis=1); dr = np.roll(d, -1, axis=1)
        gx = (3.0 * (ur - ul) + 10.0 * (r - l) + 3.0 * (dr - dl)) / 32.0
        gy = (3.0 * (dl - ul) + 10.0 * (d - u) + 3.0 * (dr - ur)) / 32.0
        return gx, gy

    # 3 scales: 1px micro pores + 3px grain + 7px mineral facets
    gx1, gy1 = scharr_grad(h)
    # Box-blur 3x3 toroidal
    h2 = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) * 0.2
    gx2, gy2 = scharr_grad(h2)
    h3 = (h2 + np.roll(h2, 2, 0) + np.roll(h2, -2, 0) + np.roll(h2, 2, 1) + np.roll(h2, -2, 1)) * 0.2
    gx3, gy3 = scharr_grad(h3)

    dx = (gx1 * 0.50 + gx2 * 0.32 + gx3 * 0.18) * strength
    dy = (gy1 * 0.50 + gy2 * 0.32 + gy3 * 0.18) * strength
    # DirectX normal: +X right, -Y down (wait: in image coords +row is down, so +dy is downward slope -> -ny for OpenGL, +ny for DirectX!)
    # Check convention: raised bump on right (r > l => dx > 0) tilts normal LEFT (-X), so nx = -dx.
    # Raised bump below (d > u => dy > 0) tilts normal UP (-row = +Y_OpenGL = -Y_DirectX), so DirectX ny = -dy!
    nx = -dx
    ny = -dy
    nz = np.ones_like(nx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv; ny *= inv; nz *= inv
    out = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(out, 0.0, 1.0)


def build_mineral_grit():
    """Extract clean mortar-free granite interiors from T_SW_V32_Plinth and quilt toroidally into 2048x2048."""
    pl_bc = np.asarray(Image.open(TEX_DIR / "T_SW_V32_Plinth_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    pl_n  = np.asarray(Image.open(TEX_DIR / "T_SW_V32_Plinth_N.png").convert("RGB"), dtype=np.float32) / 255.0
    pl_o  = np.asarray(Image.open(TEX_DIR / "T_SW_V32_Plinth_ORM.png").convert("RGB"), dtype=np.float32) / 255.0
    H, W, _ = pl_bc.shape
    assert H == 2048 and W == 2048, f"Unexpected Plinth size: {W}x{H}"

    # Strictly mortar-free stone-interior boxes (generous >=32px inset from every mortar seam!)
    crop_boxes = [
        (75,  275, 435,  915),
        (75,  275, 1115, 1605),
        (425, 620, 285,  745),
        (425, 620, 930,  1275),
        (425, 620, 1455, 1815),
        (765, 955, 505,  1015),
        (765, 955, 1225, 1645),
        (1105, 1300, 800, 1305),
        (1105, 1300, 1500, 1940),
        (1455, 1645, 1125, 1640),
        (1790, 1975, 155,  625),
        (1790, 1975, 1385, 1925),
    ]

    # Build square 180x180 pure stone-interior stamps (100% mortar-free!)
    stamps_bc, stamps_n, stamps_o = [], [], []
    sz = 180
    target_mean = np.array([0.45, 0.445, 0.435], dtype=np.float32)
    for y0, y1, x0, x1 in crop_boxes:
        ch = y1 - y0
        cw = x1 - x0
        if ch < sz or cw < sz:
            continue
        xs = [x0] if cw < sz + 110 else [x0 + 8, x1 - sz - 8]
        yc = y0 + (ch - sz) // 2
        for sx in xs:
            p_bc = pl_bc[yc:yc+sz, sx:sx+sz].copy()
            p_n  = pl_n[yc:yc+sz,  sx:sx+sz].copy()
            p_o  = pl_o[yc:yc+sz,  sx:sx+sz].copy()
            # Reject any accidental dark horizontal/vertical seam line (edge min luminance check)
            if p_bc.min() < 0.08:
                continue
            m_bc = p_bc.mean(axis=(0, 1), keepdims=True)
            p_bc = np.clip((p_bc - m_bc) * 1.12 + target_mean[None, None, :], 0.08, 0.92)
            stamps_bc.append(p_bc)
            stamps_n.append(p_n)
            stamps_o.append(p_o)

    print(f"[MineralGrit] Extracted {len(stamps_bc)} mortar-free {sz}x{sz} granite core stamps from Plinth!", flush=True)

    # Smooth circular raised-cosine radial mask for zero-edge toroidal stamp splatting
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    rr = np.hypot((xx - sz * 0.5) / (sz * 0.48), (yy - sz * 0.5) / (sz * 0.48))
    w_mask = np.clip(0.5 + 0.5 * np.cos(np.clip(rr, 0.0, 1.0) * math.pi), 0.0, 1.0)
    w_mask = (w_mask ** 1.45).astype(np.float32)

    # Accumulate dense jittered toroidal grid (step=128 -> 16x16=256 overlapping rotated/flipped stamps!)
    acc_bc = np.zeros((RES, RES, 3), dtype=np.float32)
    acc_n  = np.zeros((RES, RES, 3), dtype=np.float32)
    acc_o  = np.zeros((RES, RES, 3), dtype=np.float32)
    acc_w  = np.zeros((RES, RES, 1), dtype=np.float32)

    rng = np.random.default_rng(20261222)
    step = 112
    grid_n = RES // step + 1
    for gy in range(grid_n):
        for gx in range(grid_n):
            idx = int(rng.integers(0, len(stamps_bc)))
            rot = int(rng.integers(0, 4))
            flp = bool(rng.integers(0, 2))
            s_bc = stamps_bc[idx]
            s_n  = stamps_n[idx] * 2.0 - 1.0  # tangent [-1, 1]
            s_o  = stamps_o[idx]
            if flp:
                s_bc = np.flip(s_bc, axis=1)
                s_o  = np.flip(s_o,  axis=1)
                s_n  = np.flip(s_n,  axis=1).copy()
                s_n[..., 0] = -s_n[..., 0]
            if rot > 0:
                s_bc = np.rot90(s_bc, k=rot)
                s_o  = np.rot90(s_o,  k=rot)
                s_n  = np.rot90(s_n,  k=rot).copy()
                # Rotate tangent normal XY (DirectX: +X right, -Y down -> CCW rot90 maps +X->+Y_up(-Y_dx), -Y_dx->-X)
                for _ in range(rot):
                    nx, ny = s_n[..., 0].copy(), s_n[..., 1].copy()
                    # CCW 90 deg in image space: old +x (right) becomes up (-row => -ny_dx); old +row (+ny_dx) becomes right (+x)
                    s_n[..., 0] = ny
                    s_n[..., 1] = -nx

            cy = (gy * step + int(rng.integers(-32, 33))) % RES
            cx = (gx * step + int(rng.integers(-32, 33))) % RES
            ys = (cy + np.arange(sz) - sz // 2) % RES
            xs = (cx + np.arange(sz) - sz // 2) % RES
            wm = w_mask[..., None]
            # Use ix_ for exact toroidal wrap splat
            iy, ix = np.ix_(ys, xs)
            acc_bc[iy, ix] += s_bc * wm
            acc_n[iy, ix]  += s_n  * wm
            acc_o[iy, ix]  += s_o  * wm
            acc_w[iy, ix]  += wm

    # Second medium-scale pass (scale 1.5x -> 360x360 stamps) to break any 112px rhythm and add larger fracture shelves!
    sz2 = 360
    yy2, xx2 = np.mgrid[0:sz2, 0:sz2].astype(np.float32)
    rr2 = np.hypot((xx2 - sz2 * 0.5) / (sz2 * 0.48), (yy2 - sz2 * 0.5) / (sz2 * 0.48))
    w2 = (np.clip(0.5 + 0.5 * np.cos(np.clip(rr2, 0.0, 1.0) * math.pi), 0.0, 1.0) ** 1.6).astype(np.float32) * 0.55
    step2 = 220
    for gy in range(RES // step2 + 1):
        for gx in range(RES // step2 + 1):
            idx = int(rng.integers(0, len(stamps_bc)))
            s_bc = np.asarray(Image.fromarray((stamps_bc[idx] * 255).astype(np.uint8)).resize((sz2, sz2), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
            s_o  = np.asarray(Image.fromarray((stamps_o[idx]  * 255).astype(np.uint8)).resize((sz2, sz2), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
            s_n  = (np.asarray(Image.fromarray((stamps_n[idx] * 255).astype(np.uint8)).resize((sz2, sz2), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0) * 2.0 - 1.0
            rot = int(rng.integers(0, 4))
            if rot > 0:
                s_bc = np.rot90(s_bc, k=rot)
                s_o  = np.rot90(s_o,  k=rot)
                s_n  = np.rot90(s_n,  k=rot).copy()
                for _ in range(rot):
                    nx, ny = s_n[..., 0].copy(), s_n[..., 1].copy()
                    s_n[..., 0] = ny; s_n[..., 1] = -nx
            cy = (gy * step2 + int(rng.integers(-55, 56))) % RES
            cx = (gx * step2 + int(rng.integers(-55, 56))) % RES
            ys = (cy + np.arange(sz2) - sz2 // 2) % RES
            xs = (cx + np.arange(sz2) - sz2 // 2) % RES
            iy, ix = np.ix_(ys, xs)
            wm = w2[..., None]
            acc_bc[iy, ix] += s_bc * wm
            acc_n[iy, ix]  += s_n  * wm
            acc_o[iy, ix]  += s_o  * wm
            acc_w[iy, ix]  += wm

    w_safe = np.maximum(acc_w, 1e-5)
    bc = acc_bc / w_safe
    n_vec = acc_n / w_safe
    orm = acc_o / w_safe

    # Restore sharp local mineral micro-contrast (overlapping Gaussian-like splats soften ~15% variance)
    bc_mean = bc.mean(axis=(0, 1), keepdims=True)
    bc = np.clip((bc - bc_mean) * 1.48 + np.array([[[0.46, 0.455, 0.445]]], dtype=np.float32), 0.08, 0.92)

    # Add ultra-crisp 1-3px mineral pores & quartz speckles (periodic!)
    grit = periodic_fbm(RES, [(32, 0.25), (96, 0.35), (256, 0.40)], seed=101)
    bc = np.clip(bc * (0.86 + grit[..., None] * 0.28), 0.06, 0.94)

    # Combine rotated photo tangent normals + crisp height-derived micro-pore normal
    lum = bc[..., 0] * 0.299 + bc[..., 1] * 0.587 + bc[..., 2] * 0.114
    h_comb = np.clip(lum * 0.72 + grit * 0.28, 0.0, 1.0)
    n_micro = height_to_dx_normal(h_comb, strength=3.4) * 2.0 - 1.0
    n_fin = np.zeros_like(n_vec)
    n_fin[..., 0] = n_vec[..., 0] * 0.90 + n_micro[..., 0] * 0.85
    n_fin[..., 1] = n_vec[..., 1] * 0.90 + n_micro[..., 1] * 0.85
    n_fin[..., 2] = np.maximum(0.35, n_vec[..., 2])
    inv_l = 1.0 / np.sqrt(np.sum(n_fin * n_fin, axis=-1, keepdims=True) + 1e-8)
    n_fin = np.clip(n_fin * inv_l * 0.5 + 0.5, 0.0, 1.0)

    # Clean porous mineral ORM: R=AO (0.58..1.0), G=Roughness (0.72..0.95), B=0.0 dielectric
    ao_ch  = np.clip(0.58 + lum * 0.46 - (1.0 - grit) * 0.14, 0.45, 1.0)
    rgh_ch = np.clip(0.74 + (1.0 - lum) * 0.20 + (grit - 0.5) * 0.14, 0.68, 0.96)
    met_ch = np.zeros_like(ao_ch)
    orm_fin = np.stack([ao_ch, rgh_ch, met_ch], axis=-1)

    for suf, arr in (("BC", bc), ("N", n_fin), ("ORM", orm_fin)):
        out_p = TEX_DIR / f"T_SW_MineralGrit_{suf}.png"
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB").save(out_p, optimize=True)
        print(f"[MineralGrit] Saved {out_p} | mean={arr.mean():.3f} std={arr.std():.3f}", flush=True)


def build_rust_crust():
    """Synthesize 100% seamless non-ribbed flaking cast-iron oxide rust from real T_SW_ForgeIron."""
    fe_bc = np.asarray(Image.open(TEX_DIR / "T_SW_ForgeIron_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    fe_n  = np.asarray(Image.open(TEX_DIR / "T_SW_ForgeIron_N.png").convert("RGB"), dtype=np.float32) / 255.0
    fe_o  = np.asarray(Image.open(TEX_DIR / "T_SW_ForgeIron_ORM.png").convert("RGB"), dtype=np.float32) / 255.0

    # Organic flaking rust layers (zero straight lines, 100% toroidal seamless!)
    n_mac  = periodic_fbm(RES, [(6, 0.40), (14, 0.35), (32, 0.25)], seed=303)
    n_med  = periodic_fbm(RES, [(20, 0.35), (48, 0.35), (112, 0.30)], seed=404)
    n_fine = periodic_fbm(RES, [(96, 0.45), (256, 0.55)], seed=505)

    # Real ForgeIron luminance preserves authentic pitted hammer dimples & corrosion craters!
    fe_lum = fe_bc[..., 0] * 0.299 + fe_bc[..., 1] * 0.587 + fe_bc[..., 2] * 0.114
    fe_rel = np.clip((fe_lum - fe_lum.mean()) / max(fe_lum.std(), 1e-4) * 0.18 + 0.5, 0.0, 1.0)

    # Blend 4 authentic Victorian foundry iron-oxide tones (dark mill-scale, deep burnt-umber, rust-brown, ochre scale flecks)
    c_scale = np.array([0.13, 0.095, 0.080], dtype=np.float32)   # dark iron-oxide pit
    c_umber = np.array([0.26, 0.125, 0.072], dtype=np.float32)   # deep damp foundry rust
    c_rust  = np.array([0.41, 0.195, 0.095], dtype=np.float32)   # classic flaking hematite crust
    c_ochre = np.array([0.52, 0.285, 0.130], dtype=np.float32)   # dry oxidized scale ridges

    t1 = np.clip((n_mac * 0.60 + fe_rel * 0.40 - 0.18) / 0.64, 0.0, 1.0)[..., None]
    t2 = np.clip((n_med * 0.55 + n_fine * 0.45 - 0.38) / 0.45, 0.0, 1.0)[..., None]
    t3 = np.clip((n_med * 0.50 + fe_rel * 0.50 - 0.62) / 0.30, 0.0, 1.0)[..., None]

    bc = c_scale * (1.0 - t1) + c_umber * t1
    bc = bc * (1.0 - t2 * 0.72) + c_rust * (t2 * 0.72)
    bc = bc * (1.0 - t3 * 0.48) + c_ochre * (t3 * 0.48)
    # Modulate with real hammered iron pitting contrast
    bc = np.clip(bc * (0.76 + fe_rel[..., None] * 0.48) * (0.88 + n_fine[..., None] * 0.24), 0.04, 0.85)

    # Flaking crust height -> crisp multi-scale DirectX normal combined with real ForgeIron normal
    # Sharp blistered rust-flake steps via thresholded med noise
    flake_step = np.clip((n_med - 0.46) * 4.5, 0.0, 1.0)
    h_rust = np.clip(fe_rel * 0.45 + flake_step * 0.30 + n_fine * 0.25, 0.0, 1.0)
    n_crust = height_to_dx_normal(h_rust, strength=4.2) * 2.0 - 1.0
    n_fe    = fe_n * 2.0 - 1.0
    n_fin   = np.zeros_like(n_fe)
    n_fin[..., 0] = n_fe[..., 0] * 0.68 + n_crust[..., 0] * 0.95
    n_fin[..., 1] = n_fe[..., 1] * 0.68 + n_crust[..., 1] * 0.95
    n_fin[..., 2] = np.maximum(0.32, n_fe[..., 2])
    inv_l = 1.0 / np.sqrt(np.sum(n_fin * n_fin, axis=-1, keepdims=True) + 1e-8)
    n_fin = np.clip(n_fin * inv_l * 0.5 + 0.5, 0.0, 1.0)

    # Matte crusty rust ORM: R=AO (0.50..1.0), G=Roughness (0.78..0.96), B=0.05 (trace unrusted iron speck)
    ao_ch  = np.clip(fe_o[..., 0] * 0.55 + (0.55 + h_rust * 0.45) * 0.45, 0.42, 1.0)
    rgh_ch = np.clip(0.80 + (1.0 - fe_rel) * 0.14 + (n_fine - 0.5) * 0.10, 0.76, 0.96)
    met_ch = np.clip((0.35 - t1[..., 0]) * 0.45, 0.0, 0.18)
    orm_fin = np.stack([ao_ch, rgh_ch, met_ch], axis=-1)

    for suf, arr in (("BC", bc), ("N", n_fin), ("ORM", orm_fin)):
        out_p = TEX_DIR / f"T_SW_RustCrust_{suf}.png"
        Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB").save(out_p, optimize=True)
        print(f"[RustCrust] Saved {out_p} | mean={arr.mean():.3f} std={arr.std():.3f}", flush=True)


if __name__ == "__main__":
    build_mineral_grit()
    build_rust_crust()
    print("MICRO_DETAIL_R3_DONE", flush=True)
