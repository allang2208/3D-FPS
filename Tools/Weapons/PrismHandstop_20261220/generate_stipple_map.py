"""Generate 2048x2048 bold organic-labyrinth laser stipple Height/Mask map matching the Emissary Handbrake reference."""
from pathlib import Path
import sys
import cv2, numpy as np

out_dir = Path(sys.argv[1]).resolve()
out_dir.mkdir(parents=True, exist_ok=True)

W, H = 2048, 2048

def tileable_noise(freq_lo, freq_hi, seed, y_aspect=1.24):
    r = np.random.default_rng(seed)
    n = r.standard_normal((H, W)).astype(np.float32)
    F = np.fft.rfft2(n)
    fy = (np.fft.fftfreq(H)[:, None] * H) / y_aspect
    fx = np.fft.rfftfreq(W)[None, :] * W
    rad = np.hypot(fx, fy)
    band = np.exp(-0.5 * ((np.log2(np.maximum(rad, 0.5)) - np.log2(0.5 * (freq_lo + freq_hi))) / 0.42) ** 2)
    band[(rad < freq_lo * 0.45) | (rad > freq_hi * 1.9)] = 0.0
    out = np.fft.irfft2(F * band, s=(H, W)).astype(np.float32)
    out /= max(1e-6, float(out.std()))
    return out

# 1) Bold, crisp meandering organic-labyrinth ridges calibrated to elongated 76.5 mm handbrake blade!
base1 = tileable_noise(24, 52, 101, y_aspect=1.24)
base2 = tileable_noise(28, 60, 202, y_aspect=1.24)
# 2) Domain-warp coords into authentic jagged-organic laser-etched labyrinth strokes
wx = tileable_noise(12, 28, 303, y_aspect=1.24) * 18.0
wy = tileable_noise(12, 28, 404, y_aspect=1.24) * 18.0
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
mx = (xx + wx) % W
my = (yy + wy) % H
warped1 = cv2.remap(base1, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
warped2 = cv2.remap(base2, (xx - wy * 0.8) % W, (yy + wx * 0.8) % H, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)

ridge_net = np.minimum(np.abs(warped1) * 1.18, np.abs(warped2) * 1.25 + 0.14)
pebble = tileable_noise(120, 240, 505, y_aspect=1.24) * 0.06

# Crisp laser-etched wall profile with deep dark valleys & flat matte polymer plateaus
raw_h = np.clip((ridge_net - 0.25) / 0.19, 0.0, 1.0)
h_sharp = raw_h * raw_h * (3.0 - 2.0 * raw_h)
h_final = np.clip(h_sharp * (0.92 + pebble) + (1.0 - h_sharp) * np.clip(0.05 + pebble * 0.4, 0.0, 0.12), 0.0, 1.0)

# UV-space recessed teardrop stipple mask (u=0.5 front +X, v=0 neck, v=1 bottom pinky lip)
u_ang = (xx / W - 0.5) * (2.0 * np.pi)
v_t   = yy / H

a_lim = np.radians(118.0 - 20.0 * v_t)
t_lo  = 0.050 + 0.018 * (np.abs(u_ang) / np.pi)
t_hi  = 0.880 - 0.066 * ((np.abs(u_ang) / np.maximum(0.2, a_lim)) ** 1.7)

d_u  = (a_lim - np.abs(u_ang)) / np.radians(3.4)
d_t0 = (v_t - t_lo) / 0.011
d_t1 = (t_hi - v_t) / 0.013
mask = np.clip(np.minimum(np.minimum(d_u, d_t0), d_t1), 0.0, 1.0)
mask = mask * mask * (3.0 - 2.0 * mask)

# Smooth molded Nylon-66 perimeter frame surrounding the recessed stipple pocket
frame_grain = np.clip(0.95 + tileable_noise(150, 300, 606, y_aspect=1.24) * 0.025, 0.88, 1.0)
height_map = frame_grain * (1.0 - mask) + (0.04 + 0.86 * h_final) * mask

cv2.imwrite(str(out_dir / 'stipple_height_2k.png'), (np.clip(height_map, 0, 1) * 65535.0 + 0.5).astype(np.uint16))
cv2.imwrite(str(out_dir / 'stipple_valley_2k.png'), (np.clip(mask * (1.0 - h_sharp), 0, 1) * 255.0 + 0.5).astype(np.uint8))
print('STIPPLE_2K_DONE ->', out_dir)
