"""Synthesize dedicated seamless 2048x2048 PBR Texture Set (BaseColor, ORM, NormalDX) for the upgraded
72-segment PSO-1 Near-Eye Ocular Assembly:
  - V in [0.00, 0.24]: CNC Hard-Anodized Matte-Black Aluminum Ocular Bell + 96-Tooth Diopter Knurl + Soviet Diopter Ticks
  - V in [0.24, 0.78]: Sculpted Vulcanized EPDM Rubber Accordion Eyecup + Velvet Anti-Glare Rolled Eye Lip (ZERO glare speckles!)
  - V in [0.78, 1.00]: Recessed Wide-Bore Anti-Glare Stepped Optical Retaining Ring + Concentric Light-Trap Lathe Grooves
U in [0, 1] is 100% periodic seamless (0..360 deg wrap, ZERO vertical seam!).
"""
import sys, math, time
import numpy as np
import cv2
from pathlib import Path

t0 = time.time()
out_dir = Path(sys.argv[1]).resolve()
out_dir.mkdir(parents=True, exist_ok=True)

RES = 2048
rng = np.random.default_rng(202612232)

def lin_to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * (c ** (1.0 / 2.4)) - 0.055)

def periodic_fbm_2d(res, octaves):
    """Horizontally seamless (U-periodic) multi-scale fBm noise via wrap-padded cubic upsampling."""
    acc = np.zeros((res, res), dtype=np.float32)
    for freq_u, freq_v, w in octaves:
        n = rng.random((freq_v, freq_u), dtype=np.float32)
        # Pad horizontally with periodic wrap so U=0 and U=1 match to machine precision!
        pad = 2
        n_pad = np.concatenate([n[:, -pad:], n, n[:, :pad]], axis=1)
        up_w = int(round(res * (freq_u + 2 * pad) / freq_u))
        up = cv2.resize(n_pad, (up_w, res), interpolation=cv2.INTER_CUBIC)
        x0 = int(round(res * pad / freq_u))
        acc += up[:, x0:x0 + res] * w
    return np.clip(acc, 0.0, 1.0)

# UV grids: u in [0, 1) periodic (angle around optical axis), v=0 bottom (front join), v=1 top (inner baffle)
# PNG row 0 is V=1 (top), row RES-1 is V=0 (bottom)!
u_1d = np.linspace(0.0, 1.0, RES, endpoint=False, dtype=np.float32)
v_1d = np.linspace(1.0, 0.0, RES, dtype=np.float32)
U, V = np.meshgrid(u_1d, v_1d)
ANG = U * (2.0 * math.pi)

# Seamless multi-scale procedural fields
rub_micro  = periodic_fbm_2d(RES, ((128, 128, 0.25), (384, 384, 0.45), (1024, 1024, 0.30)))
rub_macro  = periodic_fbm_2d(RES, ((16, 16, 0.55), (48, 48, 0.45)))
metal_fin  = periodic_fbm_2d(RES, ((64, 128, 0.40), (256, 512, 0.60)))
# Fine concentric lathe micro-turning along V (high freq V, low freq U)
lathe_line = np.sin(V * 2.0 * math.pi * 420.0) * 0.5 + 0.5

bc = np.zeros((RES, RES, 3), dtype=np.float32)
ao = np.ones((RES, RES), dtype=np.float32)
rough = np.full((RES, RES), 0.74, dtype=np.float32)
metal = np.zeros((RES, RES), dtype=np.float32)
height = np.zeros((RES, RES), dtype=np.float32)

# ------------------------------------------------------------------------------
# ZONE 1 (V in [0.00, 0.24]): CNC Hard-Anodized Ocular Housing & Diopter Collar
# ------------------------------------------------------------------------------
m_metal = V < 0.24
anod_col = np.array([0.028, 0.032, 0.038], dtype=np.float32) * (0.88 + 0.22 * rub_macro[:, :, None] + 0.06 * metal_fin[:, :, None])
bc    = np.where(m_metal[:, :, None], anod_col, bc)
rough = np.where(m_metal, 0.34 + (metal_fin - 0.5) * 0.06 + (rub_macro - 0.5) * 0.04, rough)
metal = np.where(m_metal, 0.88, metal)
height = np.where(m_metal, (lathe_line - 0.5) * 0.09 + (metal_fin - 0.5) * 0.06, height)

# Chamfer grooves bordering the knurled diopter band (V = 0.065 and V = 0.175)
g_chamf = m_metal & ((np.abs(V - 0.065) < 0.006) | (np.abs(V - 0.175) < 0.006) | (np.abs(V - 0.232) < 0.008))
height = np.where(g_chamf, -0.75, height)
ao     = np.where(g_chamf, 0.52, ao)
# Subtle bare-aluminum chamfer glint right beside the groove edges
g_edge = m_metal & ((np.abs(np.abs(V - 0.065) - 0.008) < 0.003) | (np.abs(np.abs(V - 0.175) - 0.008) < 0.003))
bc     = np.where(g_edge[:, :, None], np.array([0.11, 0.12, 0.135], dtype=np.float32)[None, None, :], bc)
rough  = np.where(g_edge, 0.23, rough)
metal  = np.where(g_edge, 0.96, metal)

# 96-Tooth Crisp CNC Axial Knurling on Diopter Band (V in [0.072, 0.168])
m_knurl = (V > 0.072) & (V < 0.168)
knurl_wave = np.clip(np.sin(ANG * 96.0) * 1.35, -1.0, 1.0) * 0.5 + 0.5
# Smooth fade at band top/bottom ends
k_fade = np.clip(np.minimum((V - 0.072) / 0.008, (0.168 - V) / 0.008), 0.0, 1.0)
height = np.where(m_knurl, (knurl_wave - 0.5) * 1.45 * k_fade, height)
ao     = np.where(m_knurl, 1.0 - (1.0 - knurl_wave) * 0.42 * k_fade, ao)
rough  = np.where(m_knurl, rough - 0.05 * knurl_wave * k_fade + 0.08 * (1.0 - knurl_wave) * k_fade, rough)

# Clean Soviet white diopter witness ticks on top smooth collar ring (V in [0.186, 0.220], U centered around 0.25 = top 12h!)
# Note: in our lathe revolution, angle 0 = +X (or right), angle pi/2 (U=0.25) = +Z (12 o'clock top)!
d_u = ((U - 0.25 + 0.5) % 1.0) - 0.5  # [-0.5, 0.5] centered at 12h top
tick_mask = np.zeros((RES, RES), dtype=bool)
for k in range(-3, 4):
    du_k = np.abs(d_u - k * 0.018)
    v_top = 0.214 if k == 0 else (0.209 if abs(k) == 3 else 0.204)
    tick_mask |= (du_k < 0.0016) & (V > 0.190) & (V < v_top)
# Small '+' on left (k=-4) and '-' on right (k=+4)
plus_m = ((np.abs(d_u + 0.078) < 0.0014) & (V > 0.193) & (V < 0.209)) | \
         ((np.abs(d_u + 0.078) < 0.0075) & (np.abs(V - 0.201) < 0.0014))
minus_m = (np.abs(d_u - 0.078) < 0.0075) & (np.abs(V - 0.201) < 0.0014)
diop_ink = tick_mask | plus_m | minus_m
wht_ink = np.array([0.62, 0.65, 0.68], dtype=np.float32)
bc     = np.where(diop_ink[:, :, None], wht_ink[None, None, :], bc)
rough  = np.where(diop_ink, 0.40, rough)
metal  = np.where(diop_ink, 0.0, metal)
height = np.where(diop_ink, -0.25, height)

# ------------------------------------------------------------------------------
# ZONE 2 (V in [0.24, 0.78]): Sculpted Vulcanized EPDM Rubber Accordion & Velvet Rolled Lip
# ------------------------------------------------------------------------------
m_rub = (V >= 0.24) & (V < 0.78)
# Deep rich charcoal-black vulcanized EPDM rubber (never chalky gray, never pitch-black flat void!)
rub_col = np.array([0.016, 0.018, 0.020], dtype=np.float32) * (0.88 + 0.22 * rub_macro[:, :, None] + 0.10 * (rub_micro[:, :, None] - 0.5))

# Accordion pleats occupy V in [0.32, 0.62] (crests at V=0.40, 0.54; troughs at V=0.33, 0.47, 0.60)
# Subtle authentic rubber crevice darkening in pleats + soft handling sheen on outer crests!
trough_1 = np.exp(-((V - 0.33) / 0.026) ** 2)
trough_2 = np.exp(-((V - 0.47) / 0.028) ** 2)
trough_3 = np.exp(-((V - 0.60) / 0.025) ** 2)
pleat_trough = np.clip(trough_1 + trough_2 + trough_3, 0.0, 1.0)
crest_1 = np.exp(-((V - 0.40) / 0.028) ** 2)
crest_2 = np.exp(-((V - 0.54) / 0.028) ** 2)
pleat_crest = np.clip(crest_1 + crest_2, 0.0, 1.0)

# Rolled eye-facing lip zone (V in [0.68, 0.78]): ULTRA-VELVET ANTI-GLARE MATTE RUBBER!
lip_velvet = np.clip((V - 0.64) / 0.06, 0.0, 1.0) * (V < 0.78)

rub_ao = np.clip(1.0 - 0.34 * pleat_trough - 0.15 * np.exp(-((V - 0.245) / 0.012) ** 2), 0.52, 1.0)
rub_rough = 0.72 + (rub_micro - 0.5) * 0.08 + (rub_macro - 0.5) * 0.05 \
            - 0.09 * pleat_crest + 0.08 * pleat_trough + 0.12 * lip_velvet
# Subtle molded rubber micro-stipple (super fine & calm on eye-facing lip so ZERO white sparkles!)
rub_h_amp = np.where(V > 0.66, 0.12, 0.22)
rub_h = (rub_micro - 0.5) * rub_h_amp

# Subtle realistic injection-mold micro-parting line at 6 o'clock underside (U = 0.75) on outer rubber only!
d_u6 = np.abs(((U - 0.75 + 0.5) % 1.0) - 0.5)
mold_seam = m_rub & (V < 0.66) & (d_u6 < 0.0012)
rub_h = np.where(mold_seam, rub_h + 0.16, rub_h)

bc     = np.where(m_rub[:, :, None], rub_col * (0.85 + 0.15 * rub_ao[:, :, None]), bc)
ao     = np.where(m_rub, rub_ao, ao)
rough  = np.where(m_rub, np.clip(rub_rough, 0.56, 0.89), rough)
metal  = np.where(m_rub, 0.0, metal)
height = np.where(m_rub, rub_h, height)

# ------------------------------------------------------------------------------
# ZONE 3 (V in [0.78, 1.00]): Recessed Anti-Glare Stepped Optical Retaining Ring & Light-Trap Baffle
# ------------------------------------------------------------------------------
m_in = V >= 0.78
# Precision concentric anti-reflection light-trap lathe grooves!
trap_grooves = np.sin((V - 0.78) * 2.0 * math.pi * 165.0) * 0.5 + 0.5
in_col = np.array([0.007, 0.008, 0.010], dtype=np.float32) * (0.82 + 0.30 * trap_grooves[:, :, None])
bc     = np.where(m_in[:, :, None], in_col, bc)
ao     = np.where(m_in, 0.58 + 0.42 * trap_grooves, ao)
rough  = np.where(m_in, 0.84 + (rub_micro - 0.5) * 0.05, rough)
metal  = np.where(m_in, 0.28, metal)
height = np.where(m_in, (trap_grooves - 0.5) * 0.65, height)

# ------------------------------------------------------------------------------
# Synthesize Periodic Seamless DirectX Normal Map (-Y up in DX: +X right, +Y down!)
# ------------------------------------------------------------------------------
h32 = height.astype(np.float32)
# Wrap-pad horizontally for 100% periodic Sobel gradient across U=0/1 seam!
h_pad = np.concatenate([h32[:, -2:], h32, h32[:, :2]], axis=1)
gx = cv2.Sobel(h_pad, cv2.CV_32F, 1, 0, ksize=3)[:, 2:-2] * 0.22
gy = cv2.Sobel(h_pad, cv2.CV_32F, 0, 1, ksize=3)[:, 2:-2] * 0.22
nrm = np.stack([-gx, -gy, np.ones_like(gx)], axis=2)
nrm /= np.maximum(1e-6, np.linalg.norm(nrm, axis=2, keepdims=True))
n_dx_u8 = np.clip((nrm * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

bc_srgb = lin_to_srgb(np.clip(bc, 0.0, 1.0))
orm = np.stack([np.clip(ao, 0.05, 1.0), np.clip(rough, 0.05, 0.96), np.clip(metal, 0.0, 1.0)], axis=2)

def save_rgb(p, arr):
    u8 = np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)
    cv2.imwrite(str(p), cv2.cvtColor(u8, cv2.COLOR_RGB2BGR))

save_rgb(out_dir / 'T_PSO1_Ocular_BaseColor_2K.png', bc_srgb)
save_rgb(out_dir / 'T_PSO1_Ocular_ORM_2K.png', orm)
cv2.imwrite(str(out_dir / 'T_PSO1_Ocular_NormalDX_2K.png'), cv2.cvtColor(n_dx_u8, cv2.COLOR_RGB2BGR))
print(f'PSO1_OCULAR_2K_PBR_DONE ({time.time()-t0:.1f}s) -> {out_dir}', flush=True)
