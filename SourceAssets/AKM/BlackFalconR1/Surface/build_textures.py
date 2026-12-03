"""Produce the three tileable first-person finish sets for the Black Falcon exterior."""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


PROJECT = Path(__file__).resolve().parents[4]
DEST = (PROJECT / "Content").resolve().parent / "ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R1/Surface"
SIZE = 1024


def noise(rng, sigma):
    raw = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
    level = gaussian_filter(raw, sigma, mode="wrap")
    return level / max(level.std(), 1e-6)


def pebbles(rng, count):
    """Periodic jittered cell boundaries with softly convex islands between them."""
    y, x = np.indices((SIZE, SIZE), dtype=np.float32) * (count / SIZE)
    iy, ix = y.astype(int), x.astype(int)
    offsets = rng.uniform(.06, .94, (count, count, 2))
    first = np.full_like(y, 8.)
    second = first.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cy, cx = iy + dy, ix + dx
            delta = offsets[cy % count, cx % count]
            dist = np.hypot(cy + delta[..., 0] - y, cx + delta[..., 1] - x)
            second = np.minimum(second, np.maximum(first, dist))
            first = np.minimum(first, dist)
    return np.tanh((second - first) * 4.8)


def finish(name, seed):
    rng = np.random.default_rng(seed)
    fine = noise(rng, .66)
    mid = noise(rng, 2.3)
    field = noise(rng, 32.)
    if name == "Coat":
        grain = np.clip(mid * .7 + fine * .32, -2., 2.)
        stipple = np.maximum(0., grain - .65)
        height = .115 * fine + .32 * grain + .28 * stipple
        tint = np.array([51., 54., 58.])
        color = 1.45 * grain + 1.35 * field
        rough = .54 + .018 * grain + .022 * field - .025 * stipple
        metal = .035 + .005 * mid
    elif name == "Steel":
        brush = noise(rng, (.78, 17.))
        hairline = np.maximum(noise(rng, (.6, 27.)) - 1.8, 0.)
        interrupted = hairline * np.clip(.48 + .23 * noise(rng, (7., 45.)), 0., 1.)
        height = .27 * brush + .055 * fine - .37 * interrupted
        tint = np.array([82., 87., 93.])
        color = 2.4 * brush + 1.6 * field + 4.2 * interrupted
        rough = .34 + .034 * brush + .017 * field - .04 * interrupted
        metal = .83 + .011 * field
    else:
        cells = pebbles(rng, 84)
        low = gaussian_filter(cells, 1.1, mode="wrap")
        height = 1.72 * low + .16 * fine + .14 * mid
        tint = np.array([43., 44., 46.])
        color = 4.5 * (low - low.mean()) + 1.2 * mid + field
        rough = .755 - .075 * cells + .021 * field + .025 * fine
        metal = np.zeros_like(fine)

    # PNG rows run downwards. Export tangent-space OpenGL normals for DCC;
    # the UE import sets flip_green_channel to convert them once.
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * .5
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * .5
    normal = np.stack((-dx, dy, np.ones_like(dx)), axis=2)
    normal /= np.linalg.norm(normal, axis=2)[..., None]
    ao = np.clip(1. - .04 * np.maximum(0., -height), .92, 1.)
    images = {"BaseColor": tint + color[..., None], "NormalGL": (normal * .5 + .5) * 255,
              "ORM": np.stack((ao, rough, metal), axis=2) * 255}
    files = {}
    for channel, values in images.items():
        path = DEST / f"T_BF_{name}_{channel}.png"
        Image.fromarray(np.uint8(np.clip(values, 0, 255).round())).save(path, compress_level=5)
        files[channel] = path.name
    return files


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    sets = {f"BF_{name}": finish(name, seed) for name, seed in
            (("Coat", 221314), ("Steel", 665419), ("Polymer", 598207))}
    info = {"dimensions": [SIZE, SIZE], "address": "wrap", "normal_convention": "OpenGL",
            "orm_channels": ["ambient_occlusion", "roughness", "metallic"], "sets": sets}
    (DEST / "surface.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf8")
